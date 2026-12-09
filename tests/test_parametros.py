"""Biblioteca de parâmetros gerais: leitura, base fixa, envio, resumo e download."""

import io
import os
import tempfile
import zipfile

for _v in ("DATABASE_URL", "POSTGRES_URL", "POSTGRES_PRISMA_URL", "DATABASE_URL_UNPOOLED", "PGHOST", "VERCEL"):
    os.environ.pop(_v, None)
os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mkdtemp()}/parametros.db"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from api.index import app  # noqa: E402
from api._lib import parametros_gerais as pg  # noqa: E402

client = TestClient(app)

NS = 'xmlns:xs="http://www.w3.org/2001/XMLSchema" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"'
XML = f"""<?xml version="1.0" standalone="yes"?>
<_x0030_4.01>
  <MovGeralParamsForm>
    <ClassName>RM.Mov.Parametros.MovGeralParams</ClassName>
    <ClassProps>NumDecPeso</ClassProps>
    <Conteudo xsi:type="xs:int" {NS}>2</Conteudo>
  </MovGeralParamsForm>
  <MovGeralParamsForm>
    <ClassName>RM.Mov.Parametros.MovGeralParams</ClassName>
    <ClassProps>DataFimMov</ClassProps>
    <Conteudo xsi:type="xs:dateTime" {NS}>2100-12-31T00:00:00</Conteudo>
  </MovGeralParamsForm>
  <EstGeralPrdLoteParamsForm>
    <ClassName>RM.Est.Parametros.EstProdutoParams</ClassName>
    <ClassProps>UsaLote</ClassProps>
    <Conteudo xsi:type="xs:boolean" {NS}>true</Conteudo>
  </EstGeralPrdLoteParamsForm>
  <EstGeralPrdLoteParamsForm>
    <ClassName>RM.Est.Parametros.EstProdutoParams</ClassName>
    <ClassProps>MascaraNumLote</ClassProps>
  </EstGeralPrdLoteParamsForm>
  <NovaPaginaXyzParamsForm>
    <ClassName>RM.Est.Parametros.X</ClassName>
    <ClassProps>Algo</ClassProps>
    <Conteudo xsi:type="xs:string" {NS}>abc</Conteudo>
  </NovaPaginaXyzParamsForm>
</_x0030_4.01>
""".encode("utf-8")


def test_le_codigo_paginas_tipos_e_valores():
    r = pg.ler(XML)
    assert r.codigo == "04.01"
    assert r.sistema.startswith("Gestão de Estoque, Compras e Faturamento")
    assert r.total == 5
    paginas = {p["pagina"]: p["parametros"] for p in r.paginas}
    assert list(paginas) == ["Definições gerais", "Lote", "Nova Pagina Xyz"]
    geral = {p["parametro"]: p for p in paginas["Definições gerais"]}
    assert geral["NumDecPeso"]["valor"] == "2" and geral["NumDecPeso"]["tipo"] == "número"
    assert geral["DataFimMov"]["valor"] == "31/12/2100"
    lote = {p["parametro"]: p["valor"] for p in paginas["Lote"]}
    assert lote == {"UsaLote": "Sim", "MascaraNumLote": None}


def test_desescapa_nome_do_net():
    assert pg.desescapar_nome("_x0030_4.01") == "04.01"
    assert pg.desescapar_nome("Normal") == "Normal"


@pytest.mark.parametrize(
    "conteudo, trecho",
    [(b"", "vazio"), (b"<a><b>", "XML válido"), (b"<raiz><x/></raiz>", "Não encontrei parâmetros")],
)
def test_arquivo_invalido(conteudo, trecho):
    with pytest.raises(pg.FormatoInvalido, match=trecho):
        pg.ler(conteudo)


FILIAL = "materiais/parametros-gerais/filial"


def test_base_fixa_vem_do_catalogo_por_modulo():
    base = pg.indice_base()
    assert len(base) >= 250
    assert all(a.total > 0 and a.modulos and a.categoria and a.nome for a in base)
    assert len({a.chave for a in base}) == len(base)
    modulos = {m for a in base for m in a.modulos}
    assert modulos == {"contabil", "financeiro", "fiscal", "patrimonio", "materiais"}
    filial = pg.item_base(FILIAL)
    assert filial.nome == "Filial" and filial.codigo == "04.01" and filial.modulos == ("materiais",)
    assert filial.nome_arquivo == "Filial.xml"
    # o código manda no módulo: 05.xx é patrimônio, 02.xx financeiro
    assert all(a.modulos == ("patrimonio",) for a in base if a.codigo.startswith("05."))
    assert all(a.modulos == ("financeiro",) for a in base if a.codigo.startswith("02."))


def test_conteudo_da_base_nao_sai_da_pasta():
    item, conteudo = pg.conteudo_base(FILIAL)
    assert conteudo.startswith(b"<?xml") or b"_x0030_4.01" in conteudo[:200]
    for chave in ("../xml_base/x.xml", "..\\..\\api\\index.py", "/etc/passwd", "estoque/nada"):
        assert pg.conteudo_base(chave) is None
    assert pg._dentro_da_base("../../api/index.py") is None


def test_paginas_relacionadas_ao_nome():
    paginas = ["Definições gerais", "Lote", "Baixa", "Baixa (Contabilização)"]
    assert pg.paginas_relacionadas("Baixa de bens (tela 2)", paginas) == ["Baixa", "Baixa (Contabilização)"]
    assert pg.paginas_relacionadas("Algo sem relação", paginas) == []


# --- API --------------------------------------------------------------------------------


def test_fluxo_enviar_listar_resumo_baixar_excluir():
    r = client.post(
        "/api/parametros/enviar",
        files={"arquivo": ("Cliente X - Lote.xml", XML, "application/xml")},
        params={"categoria": "Clientes", "descricao": "Lote do cliente X"},
    )
    assert r.status_code == 200, r.text
    novo = r.json()
    assert novo["codigo"] == "04.01" and novo["total"] == 5 and novo["repetido"] is False
    assert novo["modulos"] == ["materiais"] and novo["categoria"] == "Clientes"
    assert novo["nome"] == "Cliente X - lote"

    assert client.post("/api/parametros/enviar", files={"arquivo": ("outro nome.xml", XML, "application/xml")}).json()["repetido"] is True

    dados = client.get("/api/parametros/listar").json()
    lista = dados["arquivos"]
    assert any(a["personalizado"] and a["id"] == novo["id"] for a in lista)
    assert sum(1 for a in lista if not a["personalizado"]) >= 250
    assert dados["modulos"]["patrimonio"] > 0 and dados["modulos"]["materiais"] > 0 and set(dados["modulos"]) == {"patrimonio", "fiscal", "financeiro", "contabil", "materiais"}
    achados = client.get("/api/parametros/listar", params={"q": "cliente lote"}).json()["arquivos"]
    assert [a["nome"] for a in achados] == ["Cliente X - lote"]
    # a busca acha pela descrição e ignora acento
    assert [a["nome"] for a in client.get("/api/parametros/listar", params={"q": "lote do cliente"}).json()["arquivos"]] == ["Cliente X - lote"]

    so_patrimonio = client.get("/api/parametros/listar", params={"modulo": "patrimonio"}).json()
    assert so_patrimonio["total"] > 0 and all("patrimonio" in a["modulos"] for a in so_patrimonio["arquivos"])
    assert "Cadastro de bens" in so_patrimonio["categorias"] and "Clientes" not in so_patrimonio["categorias"]
    ocorrencias = client.get("/api/parametros/listar", params={"modulo": "patrimonio", "categoria": "Ocorrências"}).json()
    assert ocorrencias["total"] > 0 and {a["categoria"] for a in ocorrencias["arquivos"]} == {"Ocorrências"}
    assert client.get("/api/parametros/listar", params={"q": "calculo patrimonio"}).json()["total"] >= 1

    resumo = client.get("/api/parametros/resumo", params={"id": novo["id"]}).json()
    assert resumo["arquivo"] == "Cliente X - lote" and resumo["total"] == 5
    assert resumo["relacionadas"] == ["Lote"]

    d = client.get("/api/parametros/baixar", params={"id": novo["id"]})
    assert d.status_code == 200 and d.content == XML

    _, original = pg.conteudo_base(FILIAL)
    base = client.get("/api/parametros/baixar", params={"chave": FILIAL})
    assert base.content == original and "Filial.xml" in base.headers["content-disposition"]
    assert client.get("/api/parametros/resumo", params={"chave": FILIAL}).json()["total"] == 121

    z = client.post("/api/parametros/baixar-varios", json={"chaves": [FILIAL, "patrimonio/ocorrencias/ocorrencias-de-bens"], "ids": [novo["id"]]})
    assert z.status_code == 200
    nomes = zipfile.ZipFile(io.BytesIO(z.content)).namelist()
    assert nomes == ["Filial.xml", "Ocorrências de bens.xml", "Cliente X - lote.xml"]

    assert client.delete(f"/api/parametros/{novo['id']}").status_code == 200
    assert client.get("/api/parametros/baixar", params={"id": novo["id"]}).status_code == 404


def test_cadastro_de_nome_descricao_e_modulo():
    r = client.put("/api/parametros/cadastro", json={
        "chave": FILIAL, "nome": "Filial (padrão)", "descricao": "Numeração e dados da filial", "categoria": "", "modulos": ["fiscal"],
    })
    assert r.status_code == 200, r.text
    item = r.json()
    assert item["nome"] == "Filial (padrão)" and item["modulos"] == ["fiscal"] and item["categoria"] == "Parâmetros gerais"
    assert client.get("/api/parametros/listar", params={"q": "numeracao da filial"}).json()["arquivos"][0]["chave"] == FILIAL
    assert all(a.get("chave") != FILIAL for a in client.get("/api/parametros/listar", params={"modulo": "materiais"}).json()["arquivos"])
    # chave antiga (compras/estoque/faturamento) filtra o módulo único
    assert client.get("/api/parametros/listar", params={"modulo": "estoque"}).json()["total"] == client.get(
        "/api/parametros/listar", params={"modulo": "materiais"}).json()["total"]
    assert "Filial%20%28padr%C3%A3o%29.xml" in client.get("/api/parametros/baixar", params={"chave": FILIAL}).headers["content-disposition"]
    # vazio volta ao padrão do arquivo
    volta = client.put("/api/parametros/cadastro", json={"chave": FILIAL}).json()
    assert volta["nome"] == "Filial" and volta["modulos"] == ["materiais"] and volta["descricao"] == ""

    enviado = client.post("/api/parametros/enviar", files={"arquivo": ("y.xml", XML.replace(b"abc", b"def"), "application/xml")}).json()
    r = client.put("/api/parametros/cadastro", json={"id": enviado["id"], "nome": "Meu lote", "categoria": "Testes", "modulos": ["faturamento"]})
    assert r.json()["nome"] == "Meu lote" and r.json()["categoria"] == "Testes" and r.json()["modulos"] == ["materiais"]
    assert client.put("/api/parametros/cadastro", json={"chave": FILIAL, "modulos": ["inexistente"]}).status_code == 422
    assert client.put("/api/parametros/cadastro", json={"chave": "nao/existe"}).status_code == 404
    assert client.put("/api/parametros/cadastro", json={"id": 999999}).status_code == 404


def test_zip_com_nome_repetido_ganha_sufixo():
    z = client.post("/api/parametros/baixar-varios", json={"chaves": [FILIAL, FILIAL]})
    assert zipfile.ZipFile(io.BytesIO(z.content)).namelist() == ["Filial.xml", "Filial (2).xml"]


def test_erros_da_api():
    assert client.post("/api/parametros/enviar", files={"arquivo": ("x.xml", b"<raiz/>", "application/xml")}).status_code == 400
    assert client.post("/api/parametros/enviar", files={"arquivo": ("x.xml", XML, "application/xml")}, params={"modulo": "rh"}).status_code == 422
    assert client.get("/api/parametros/baixar", params={"chave": "../../api/index.py"}).status_code == 404
    assert client.get("/api/parametros/baixar").status_code == 400
    assert client.post("/api/parametros/baixar-varios", json={}).status_code == 400


def test_modulos_com_contagem_das_bibliotecas():
    r = client.get("/api/modulos")
    assert r.status_code == 200
    lista = r.json()
    assert [m["chave"] for m in lista] == ["patrimonio", "fiscal", "financeiro", "contabil", "materiais"]
    por = {m["chave"]: m["bibliotecas"] for m in lista}
    assert por["patrimonio"]["parametros"] > 0 and por["patrimonio"]["xmls"] == 0
    assert por["materiais"]["xmls"] > 0 and por["materiais"]["parametros"] > 0
