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


def test_base_fixa_vem_com_os_arquivos_do_projeto():
    base = pg.indice_base()
    assert len(base) >= 30
    assert all(a.codigo == "04.01" and a.total > 0 for a in base)
    assert any(a.nome == "Filial.xml" for a in base)


def test_caminho_da_base_nao_sai_da_pasta():
    assert pg.caminho_base("Filial.xml") is not None
    for nome in ("../xml_base/x.xml", "..\\..\\api\\index.py", "/etc/passwd", "Filial.txt"):
        assert pg.caminho_base(nome) is None


# --- API --------------------------------------------------------------------------------


def test_fluxo_enviar_listar_resumo_baixar_excluir():
    r = client.post("/api/parametros/enviar", files={"arquivo": ("Cliente X - Lote.xml", XML, "application/xml")})
    assert r.status_code == 200, r.text
    novo = r.json()
    assert novo["codigo"] == "04.01" and novo["total"] == 5 and novo["repetido"] is False

    assert client.post("/api/parametros/enviar", files={"arquivo": ("outro nome.xml", XML, "application/xml")}).json()["repetido"] is True

    lista = client.get("/api/parametros/listar").json()["arquivos"]
    assert any(a["personalizado"] and a["id"] == novo["id"] for a in lista)
    assert sum(1 for a in lista if not a["personalizado"]) >= 30
    achados = client.get("/api/parametros/listar", params={"q": "cliente lote"}).json()["arquivos"]
    assert [a["nome"] for a in achados] == ["Cliente X - Lote.xml"]
    assert [a["nome"] for a in client.get("/api/parametros/listar", params={"q": "precos1"}).json()["arquivos"]] == ["Preços1.xml"]

    resumo = client.get("/api/parametros/resumo", params={"id": novo["id"]}).json()
    assert resumo["arquivo"] == "Cliente X - Lote.xml" and resumo["total"] == 5

    d = client.get("/api/parametros/baixar", params={"id": novo["id"]})
    assert d.status_code == 200 and d.content == XML

    base = client.get("/api/parametros/baixar", params={"arquivo": "Filial.xml"})
    assert base.content == (pg.PASTA_BASE / "Filial.xml").read_bytes()
    assert client.get("/api/parametros/resumo", params={"arquivo": "Filial.xml"}).json()["total"] == 121

    z = client.post("/api/parametros/baixar-varios", json={"arquivos": ["Filial.xml", "Preços1.xml"], "ids": [novo["id"]]})
    assert z.status_code == 200
    nomes = zipfile.ZipFile(io.BytesIO(z.content)).namelist()
    assert nomes == ["Filial.xml", "Preços1.xml", "Cliente X - Lote.xml"]

    assert client.delete(f"/api/parametros/{novo['id']}").status_code == 200
    assert client.get("/api/parametros/baixar", params={"id": novo["id"]}).status_code == 404


def test_zip_com_nome_repetido_ganha_sufixo():
    z = client.post("/api/parametros/baixar-varios", json={"arquivos": ["Filial.xml", "Filial.xml"]})
    assert zipfile.ZipFile(io.BytesIO(z.content)).namelist() == ["Filial.xml", "Filial (2).xml"]


def test_erros_da_api():
    assert client.post("/api/parametros/enviar", files={"arquivo": ("x.xml", b"<raiz/>", "application/xml")}).status_code == 400
    assert client.get("/api/parametros/baixar", params={"arquivo": "../../api/index.py"}).status_code == 404
    assert client.get("/api/parametros/baixar").status_code == 400
    assert client.post("/api/parametros/baixar-varios", json={}).status_code == 400
