import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
# Banco descartável, definido ANTES de importar a API.
for _v in ("DATABASE_URL", "POSTGRES_URL", "POSTGRES_PRISMA_URL", "DATABASE_URL_UNPOOLED", "PGHOST", "VERCEL"):
    os.environ.pop(_v, None)
os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mkdtemp()}/teste.db"

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from api.index import app  # noqa: E402
from api._lib.db import SessionLocal, engine, criar_tabelas  # noqa: E402
from api._lib.models import RegistroUso, XmlPersonalizado  # noqa: E402

client = TestClient(app)
XML = b"<?xml version='1.0'?><a><b>1</b></a>"


def _enviar(nome="meu_teste_exclusao.xml", grupo="1.1"):
    r = client.post("/api/xml/enviar", params={"grupo": grupo}, files={"arquivo": (nome, XML)})
    assert r.status_code == 200
    return r.json()["id"]


def _nomes_busca(grupo="1.1"):
    return [a["nome"] for a in client.get("/api/xml/buscar", params={"grupo": grupo}).json()["arquivos"]]


def test_exclusao_reversivel_esconde_das_buscas_e_registra_log():
    xml_id = _enviar()
    assert "meu_teste_exclusao.xml" in _nomes_busca()
    assert client.get("/api/xml/pesquisar", params={"q": "meu_teste_exclusao"}).json()["total"] == 1

    r = client.delete(f"/api/xml/personalizado/{xml_id}")
    assert r.status_code == 200

    assert "meu_teste_exclusao.xml" not in _nomes_busca()
    assert client.get("/api/xml/pesquisar", params={"q": "meu_teste_exclusao"}).json()["total"] == 0
    assert client.get(f"/api/xml/baixar-personalizado/{xml_id}").status_code == 404

    db = SessionLocal()
    try:
        linha = db.query(XmlPersonalizado).filter_by(id=xml_id).one()  # linha continua lá
        assert linha.excluido is True and linha.excluido_em is not None
        assert db.query(RegistroUso).filter_by(acao="excluir-personalizado").count() >= 1
    finally:
        db.close()


def test_excluir_duas_vezes_ou_id_inexistente_da_404():
    xml_id = _enviar("outro_teste.xml")
    assert client.delete(f"/api/xml/personalizado/{xml_id}").status_code == 200
    assert client.delete(f"/api/xml/personalizado/{xml_id}").status_code == 404
    assert client.delete("/api/xml/personalizado/999999").status_code == 404


def test_xml_fixo_nunca_e_afetado():
    antes = _nomes_busca()
    client.delete("/api/xml/personalizado/1")
    assert [n for n in antes if n.startswith("1.1.01")] == [n for n in _nomes_busca() if n.startswith("1.1.01")]


def test_migracao_adiciona_colunas_em_tabela_antiga():
    with engine.begin() as c:
        c.execute(text("DROP TABLE xml_personalizado"))
        c.execute(text(
            "CREATE TABLE xml_personalizado (id INTEGER PRIMARY KEY, criado_em DATETIME, grupo VARCHAR(10),"
            " nome_arquivo VARCHAR(255), conteudo_original TEXT, conteudo_limpo TEXT, campos_zerados INTEGER)"
        ))
        c.execute(text("INSERT INTO xml_personalizado (id, grupo, nome_arquivo) VALUES (1, '1.1', 'antigo.xml')"))
    criar_tabelas()
    criar_tabelas()  # idempotente
    assert "antigo.xml" in _nomes_busca()  # linha antiga continua visível
    assert client.delete("/api/xml/personalizado/1").status_code == 200
    assert "antigo.xml" not in _nomes_busca()


# --- Módulo e cadastro (nome amigável e finalidade) -------------------------------------


def test_grupos_trazem_o_modulo():
    grupos = {g["codigo"]: g["modulos"] for g in client.get("/api/xml/grupos").json()}
    # Compras, Estoque e Faturamento são um módulo só: todos os grupos são dele.
    assert all(m == ["materiais"] for m in grupos.values()) and "4.1" in grupos


def test_pesquisa_filtra_por_modulo():
    todos = client.get("/api/xml/pesquisar", params={"q": "nf"}).json()["resultados"]
    assert {r["grupo"][0] for r in todos} >= {"1", "2"}
    materiais = client.get("/api/xml/pesquisar", params={"q": "nf", "modulo": "materiais"}).json()["resultados"]
    assert len(materiais) == len(todos) and all(r["modulos"] == ["materiais"] for r in materiais)
    # chave antiga (link de antes da junção) continua valendo
    assert client.get("/api/xml/pesquisar", params={"q": "nf", "modulo": "compras"}).json()["total"] == len(todos)
    assert client.get("/api/xml/pesquisar", params={"q": "nf", "modulo": "fiscal"}).json()["total"] == 0
    assert client.get("/api/xml/pesquisar", params={"q": "nf", "modulo": "rh"}).status_code == 422


def test_cadastro_de_descricao_entra_na_busca():
    from api._lib.pesquisa_xml import indice_base_fixa

    item = next(i for i in indice_base_fixa() if i.grupo == "2.2")
    r = client.put("/api/xml/cadastro", json={
        "grupo": "2.2", "arquivo": item.nome, "nome": "Nota de serviço municipal", "descricao": "Usada na prefeitura zyxwv",
    })
    assert r.status_code == 200, r.text
    achados = client.get("/api/xml/pesquisar", params={"q": "zyxwv"}).json()["resultados"]
    assert [(a["grupo"], a["nome"], a["nome_amigavel"]) for a in achados] == [("2.2", item.nome, "Nota de serviço municipal")]
    lista = client.get("/api/xml/buscar", params={"grupo": "2.2"}).json()["arquivos"]
    assert next(a for a in lista if a["nome"] == item.nome)["descricao"] == "Usada na prefeitura zyxwv"

    novo = _enviar("cadastro_teste.xml", "4.1")
    assert client.put("/api/xml/cadastro", json={"id": novo, "descricao": "ajuste de inventário qwpzk"}).status_code == 200
    assert [a.get("id") for a in client.get("/api/xml/pesquisar", params={"q": "qwpzk", "modulo": "materiais"}).json()["resultados"]] == [novo]
    assert client.get("/api/xml/pesquisar", params={"q": "qwpzk", "modulo": "contabil"}).json()["total"] == 0

    assert client.put("/api/xml/cadastro", json={"grupo": "2.2", "arquivo": "../../x.xml"}).status_code == 404
    assert client.put("/api/xml/cadastro", json={"id": 999999}).status_code == 404
    assert client.put("/api/xml/cadastro", json={}).status_code == 400


def test_mesmo_xml_no_mesmo_grupo_nao_duplica():
    xml = b"<?xml version='1.0'?><a><b>repetido</b></a>"
    r1 = client.post("/api/xml/enviar", params={"grupo": "1.2"}, files={"arquivo": ("rep.xml", xml)}).json()
    r2 = client.post("/api/xml/enviar", params={"grupo": "1.2"}, files={"arquivo": ("rep_copia.xml", xml)}).json()
    assert r1["ja_existia"] is False and r2["ja_existia"] is True and r2["id"] == r1["id"]
    # Em outro grupo é outro registro; excluído não conta como existente.
    r3 = client.post("/api/xml/enviar", params={"grupo": "2.1"}, files={"arquivo": ("rep.xml", xml)}).json()
    assert r3["ja_existia"] is False and r3["id"] != r1["id"]
    assert client.delete(f"/api/xml/personalizado/{r1['id']}").status_code == 200
    r4 = client.post("/api/xml/enviar", params={"grupo": "1.2"}, files={"arquivo": ("rep.xml", xml)}).json()
    assert r4["ja_existia"] is False and r4["id"] != r1["id"]


def test_grupo_que_nao_existe_e_criado_no_envio():
    xml = b"<?xml version='1.0'?><a><b>uso e consumo</b></a>"
    assert "5.2" not in [g["codigo"] for g in client.get("/api/xml/grupos").json()]
    r = client.post("/api/xml/enviar", params={"grupo": "5.2"}, files={"arquivo": ("5202-Baixa para Uso e Consumo.xml", xml)})
    assert r.status_code == 200 and r.json()["grupo_criado"] is True
    grupos = {g["codigo"]: g for g in client.get("/api/xml/grupos").json()}
    assert grupos["5.2"]["fixo"] is False and grupos["5.2"]["label"] == "Movimentos do tipo 5.2"
    assert grupos["5.2"]["modulos"] == grupos["1.1"]["modulos"]  # tipo de movimento: Compras, Estoque e Faturamento
    assert grupos["1.1"]["fixo"] is True
    assert [a["nome"] for a in client.get("/api/xml/buscar", params={"grupo": "5.2"}).json()["arquivos"]] == [
        "5202-Baixa para Uso e Consumo.xml"
    ]
    assert client.get("/api/xml/pesquisar", params={"q": "uso consumo"}).json()["total"] >= 1
    # Outro XML no mesmo grupo: não cria de novo.
    r2 = client.post("/api/xml/enviar", params={"grupo": "5.2"}, files={"arquivo": ("5203.xml", b"<a>outro</a>")})
    assert r2.json()["grupo_criado"] is False


def test_grupo_invalido_continua_recusado():
    r = client.post("/api/xml/enviar", params={"grupo": "abc"}, files={"arquivo": ("x.xml", XML)})
    assert r.status_code == 404
    assert client.get("/api/xml/buscar", params={"grupo": "9.9"}).status_code == 404
