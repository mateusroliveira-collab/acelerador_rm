"""Biblioteca de fórmulas (.TotvsFormula): leitura, classificação, envio, pesquisa e download."""

import gzip
import os
import tempfile

for _v in ("DATABASE_URL", "POSTGRES_URL", "POSTGRES_PRISMA_URL", "DATABASE_URL_UNPOOLED", "PGHOST", "VERCEL"):
    os.environ.pop(_v, None)
os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mkdtemp()}/formulas.db"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from api.index import app  # noqa: E402
from api._lib import formulas_totvs as ft  # noqa: E402

client = TestClient(app)

PREVIEW = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="


def _item(codigo: str, titulo: str, texto: str, aplicacao: str = "T", deps: str = "", provider: str = ft.PROVIDER_FORMULA, crc: str = "123") -> str:
    return (
        "<RMSImpExpDataItem>\r\n"
        "    <produto>G</produto>\r\n"
        f"    <preview>{PREVIEW}</preview>\r\n"
        f"    <Provider>{provider}</Provider>\r\n"
        "    <Data>\r\n"
        '      <xs:schema id="NewDataSet" xmlns:xs="http://www.w3.org/2001/XMLSchema"><xs:element name="NewDataSet" /></xs:schema>\r\n'
        '      <diffgr:diffgram xmlns:diffgr="urn:schemas-microsoft-com:xml-diffgram-v1">\r\n'
        "        <NewDataSet>\r\n"
        '          <GFORMULA diffgr:id="GFORMULA1">\r\n'
        "            <CODCOLIGADA>1</CODCOLIGADA>\r\n"
        f"            <APLICACAO>{aplicacao}</APLICACAO>\r\n"
        f"            <CODIGO>{codigo}</CODIGO>\r\n"
        f"            <TITULO>{titulo}</TITULO>\r\n"
        f"            <TEXTO>{texto}</TEXTO>\r\n"
        "            <CODTIPO>1</CODTIPO>\r\n"
        "          </GFORMULA>\r\n"
        "        </NewDataSet>\r\n"
        "      </diffgr:diffgram>\r\n"
        "    </Data>\r\n"
        '    <OriginalKey><anyType xsi:type="xsd:short">1</anyType></OriginalKey>\r\n'
        f"    <DependenceItens>{deps}</DependenceItens>\r\n"
        f"    <Crc>{crc}</Crc>\r\n"
        "  </RMSImpExpDataItem>"
    )


def _arquivo(*itens: str, compactar: bool = True) -> bytes:
    xml = (ft.CABECALHO + "\r\n  ".join(itens) + ft.RODAPE).encode("utf-8")
    return gzip.compress(xml) if compactar else xml


DEP = _item("BC.001", "Base auxiliar", "KQT", crc="1")
ITENS = [
    _item("T0023", "IBS ESTADUAL", "LVL (&apos;IBS&apos;)"),
    _item("BC.009", "Base de Cálculo de IPI", "KQT * KPU", deps=DEP, crc="-5"),
    _item("1", "Valor Contábil", "TABLAF (&apos;VALORCONT&apos; , &apos;V&apos;)", aplicacao="D"),
]


# --- Leitura ------------------------------------------------------------------------


def test_le_formulas_com_codigo_titulo_sistema_e_dependencias():
    leitura = ft.ler(_arquivo(*ITENS))
    assert [f.codigo for f in leitura.formulas] == ["T0023", "BC.009", "1"]  # dependência não vira item de topo
    f = leitura.formulas[1]
    assert f.titulo == "Base de Cálculo de IPI"
    assert f.texto == "KQT * KPU"
    assert f.sistema == "Gestão de Estoque, Compras e Faturamento"
    assert f.dependencias == ["BC.001"]
    assert leitura.formulas[2].sistema == "Gestão Fiscal"
    assert leitura.formulas[0].texto == "LVL ('IBS')"
    assert len(leitura.previews) == 1  # a imagem igual é guardada uma vez


def test_remontar_devolve_o_arquivo_byte_a_byte():
    original = _arquivo(*ITENS)
    leitura = ft.ler(original)
    novo = ft.montar_arquivo([f.item_xml for f in leitura.formulas], leitura.previews)
    assert gzip.decompress(novo) == gzip.decompress(original)


def test_uma_formula_sozinha_mantem_item_e_dependencias_intactos():
    leitura = ft.ler(_arquivo(*ITENS))
    so_uma = ft.ler(ft.montar_arquivo([leitura.formulas[1].item_xml], leitura.previews))
    assert [f.codigo for f in so_uma.formulas] == ["BC.009"]
    assert ft.restaurar_item(so_uma.formulas[0].item_xml, so_uma.previews) == ITENS[1]


def test_aceita_xml_ja_descompactado():
    assert len(ft.ler(_arquivo(*ITENS, compactar=False)).formulas) == 3


def test_ignora_item_que_nao_e_formula():
    leitura = ft.ler(_arquivo(ITENS[0], _item("X", "Consulta", "SELECT 1", provider="GlbImpExpConsSQLProvider")))
    assert [f.codigo for f in leitura.formulas] == ["T0023"]
    assert leitura.ignorados == 1


@pytest.mark.parametrize(
    "conteudo, trecho",
    [
        (b"", "vazio"),
        (b"\x1f\x8b\x08\x00quebrado", "corrompido"),
        (gzip.compress(b"<NewDataSet/>"), "Exporte pelo RM"),
        (gzip.compress((ft.CABECALHO + ft.RODAPE).encode()), "nenhuma fórmula"),
        (gzip.compress((ft.CABECALHO + "<RMSImpExpDataItem><Provider>x").encode()), "incompleto"),
    ],
)
def test_arquivo_invalido_explica_o_motivo(conteudo, trecho):
    with pytest.raises(ft.FormatoInvalido, match=trecho):
        ft.ler(conteudo)


def test_nome_do_arquivo():
    assert ft.nome_do_arquivo(["T0023"]) == "T0023.TotvsFormula"
    assert ft.nome_do_arquivo(["A/B:1"]) == "A_B_1.TotvsFormula"
    assert ft.nome_do_arquivo(["1", "2", "3"]) == "formulas_3.TotvsFormula"


def test_sistema_desconhecido_mostra_a_letra():
    assert ft.nome_do_sistema("Z") == "Aplicação Z"


# --- API --------------------------------------------------------------------------------


def _enviar(conteudo: bytes, nome: str = "teste.TotvsFormula"):
    return client.post("/api/formulas/enviar", files={"arquivo": (nome, conteudo, "application/octet-stream")})


def test_fluxo_completo_enviar_pesquisar_baixar_excluir():
    original = _arquivo(*ITENS)
    r = _enviar(original, "lote.TotvsFormula")
    assert r.status_code == 200, r.text
    corpo = r.json()
    assert [f["codigo"] for f in corpo["adicionadas"]] == ["T0023", "BC.009", "1"]
    assert corpo["repetidas"] == []

    # Mesmo arquivo de novo: nada duplica.
    r2 = _enviar(original)
    assert r2.json()["adicionadas"] == [] and len(r2.json()["repetidas"]) == 3

    lista = client.get("/api/formulas/listar").json()
    assert lista["total"] == 3
    assert {s["aplicacao"]: s["total"] for s in lista["sistemas"]} == {"D": 1, "T": 2}
    bc = next(f for f in lista["formulas"] if f["codigo"] == "BC.009")
    assert bc["dependencias"] == ["BC.001"] and bc["arquivo_origem"] == "lote.TotvsFormula"

    # Pesquisa sem acento, por código e título; no texto só se pedir.
    assert [f["codigo"] for f in client.get("/api/formulas/listar", params={"q": "calculo ipi"}).json()["formulas"]] == ["BC.009"]
    assert client.get("/api/formulas/listar", params={"q": "kpu"}).json()["total"] == 0
    assert client.get("/api/formulas/listar", params={"q": "kpu", "no_texto": True}).json()["total"] == 1
    assert client.get("/api/formulas/listar", params={"aplicacao": "D"}).json()["formulas"][0]["titulo"] == "Valor Contábil"

    detalhe = client.get(f"/api/formulas/{bc['id']}").json()
    assert detalhe["texto"] == "KQT * KPU"

    # Baixar todas na ordem do arquivo = o arquivo original.
    ids = [f["id"] for f in corpo["adicionadas"]]
    d = client.get("/api/formulas/baixar", params={"ids": ",".join(map(str, ids))})
    assert d.status_code == 200
    assert "formulas_3.TotvsFormula" in d.headers["content-disposition"]
    assert gzip.decompress(d.content) == gzip.decompress(original)

    # Uma só: nome pelo código e o RM recebe o item intacto.
    d1 = client.get("/api/formulas/baixar", params={"ids": str(bc["id"])})
    assert "BC.009.TotvsFormula" in d1.headers["content-disposition"]
    assert [f.codigo for f in ft.ler(d1.content).formulas] == ["BC.009"]

    assert client.delete(f"/api/formulas/{bc['id']}").status_code == 200
    assert client.get("/api/formulas/listar").json()["total"] == 2
    assert client.get("/api/formulas/baixar", params={"ids": str(bc["id"])}).status_code == 404
    assert client.get(f"/api/formulas/{bc['id']}").status_code == 404


def test_mesma_formula_de_outra_exportacao_nao_duplica_mas_versao_nova_entra():
    primeira = _enviar(_arquivo(_item("DUP.1", "Duplicada", "KQT", crc="10"))).json()
    assert len(primeira["adicionadas"]) == 1
    # Outra exportação (Crc/FileId diferentes), mesmo conteúdo: repetida.
    outra = _enviar(_arquivo(_item("DUP.1", "Duplicada", "KQT", crc="99"))).json()
    assert outra["adicionadas"] == [] and outra["repetidas"][0]["codigo"] == "DUP.1"
    # Texto mudou: é outra versão da fórmula, entra e a lista conta as versões.
    nova = _enviar(_arquivo(_item("DUP.1", "Duplicada", "KQT * 2"))).json()
    assert len(nova["adicionadas"]) == 1
    versoes = [f["versoes"] for f in client.get("/api/formulas/listar", params={"q": "dup.1"}).json()["formulas"]]
    assert versoes == [2, 2]


def test_enviar_arquivo_invalido_da_400_com_explicacao():
    r = _enviar(b"<qualquer/>", "x.xml")
    assert r.status_code == 400
    assert "Exporte pelo RM" in r.json()["detail"]


def test_baixar_ids_invalidos():
    assert client.get("/api/formulas/baixar", params={"ids": "a,b"}).status_code == 400
    assert client.get("/api/formulas/baixar", params={"ids": ""}).status_code == 400
    assert client.get("/api/formulas/baixar", params={"ids": "999999"}).status_code == 404


def test_modulo_vem_do_sistema_e_pode_ser_corrigido():
    corpo = _enviar(_arquivo(
        _item("FIN.1", "Juros do título", "KJUROS", aplicacao="F"),
        _item("PAT.1", "Depreciação acelerada", "KDEP", aplicacao="I"),
        _item("EST.9", "Custo médio", "KCUSTO", aplicacao="T"),
    )).json()
    modulos = {f["codigo"]: f["modulos"] for f in corpo["adicionadas"]}
    assert modulos == {"FIN.1": ["financeiro"], "PAT.1": ["patrimonio"], "EST.9": ["materiais"]}
    assert ft.nome_do_sistema("I") == "Gestão Patrimonial"

    lista = client.get("/api/formulas/listar", params={"modulo": "patrimonio"}).json()
    assert [f["codigo"] for f in lista["formulas"]] == ["PAT.1"]
    assert lista["modulos"]["patrimonio"] >= 1 and lista["modulos"]["financeiro"] >= 1
    assert {s["aplicacao"] for s in lista["sistemas"]} == {"I"}

    est = next(f for f in corpo["adicionadas"] if f["codigo"] == "EST.9")
    r = client.patch(f"/api/formulas/{est['id']}", json={"descricao": "Usada na nota de entrada", "modulos": ["fiscal"]})
    assert r.status_code == 200 and r.json()["modulos"] == ["fiscal"]
    assert [f["codigo"] for f in client.get("/api/formulas/listar", params={"q": "nota de entrada"}).json()["formulas"]] == ["EST.9"]
    assert all(f["codigo"] != "EST.9" for f in client.get("/api/formulas/listar", params={"modulo": "materiais"}).json()["formulas"])
    # chave antiga (compras/estoque/faturamento) vira o módulo único
    assert client.patch(f"/api/formulas/{est['id']}", json={"descricao": "Usada na nota de entrada", "modulos": ["estoque", "compras"]}).json()["modulos"] == ["materiais"]
    assert client.get(f"/api/formulas/{est['id']}").json()["descricao"] == "Usada na nota de entrada"
    # vazio volta ao módulo do sistema
    assert client.patch(f"/api/formulas/{est['id']}", json={}).json()["modulos"] == ["materiais"]
    assert client.patch(f"/api/formulas/{est['id']}", json={"modulos": ["rh"]}).status_code == 422
    assert client.patch("/api/formulas/999999", json={}).status_code == 404


def test_enviar_com_modulo_escolhido():
    corpo = _enviar(_arquivo(_item("FAT.1", "Desconto comercial", "KDESC")), "fat.TotvsFormula")
    r = client.post(
        "/api/formulas/enviar", params={"modulo": "fiscal"},
        files={"arquivo": ("fat2.TotvsFormula", _arquivo(_item("FAT.2", "Frete", "KFRETE")), "application/octet-stream")},
    )
    assert corpo.json()["adicionadas"][0]["modulos"] == ["materiais"]
    assert r.json()["adicionadas"][0]["modulos"] == ["fiscal"]
    assert client.post(
        "/api/formulas/enviar", params={"modulo": "rh"},
        files={"arquivo": ("x.TotvsFormula", _arquivo(_item("X.1", "X", "K")), "application/octet-stream")},
    ).status_code == 422
