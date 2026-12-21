"""Bibliotecas de cadastros em JSON (séries, tipos de documento, tributos, locais de estoque e grupos de
patrimônio): envio, higienização, pesquisa e uso."""

import os
import tempfile

for _v in ("DATABASE_URL", "POSTGRES_URL", "POSTGRES_PRISMA_URL", "DATABASE_URL_UNPOOLED", "PGHOST", "VERCEL"):
    os.environ.pop(_v, None)
os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mkdtemp()}/cadastros.db"

from fastapi.testclient import TestClient  # noqa: E402

from api.index import app  # noqa: E402
from api._lib import cadastros_json as cj  # noqa: E402

client = TestClient(app)


def _tdo(codigo: str, descricao: str, **extra) -> dict:
    return {
        "id": f"1$_${codigo}",
        "CODCOLIGADA": 1,
        "CODTDO": codigo,
        "DESCRICAO": descricao,
        "RECCREATEDBY": "usuario.ficticio",
        "RECMODIFIEDON": "2026-01-01T00:00:00",
        **extra,
    }


def _enviar(tipo: str, registros, classificacoes=(), arquivo="teste.json"):
    return client.post(
        f"/api/cadastros/{tipo}/enviar",
        json={"arquivo": arquivo, "registros": list(registros), "classificacoes": list(classificacoes)},
    )


def test_tipos_tem_series_e_tipos_documento():
    tipos = {t["chave"]: t for t in client.get("/api/cadastros/tipos").json()}
    assert tipos["series"]["modulo"] == "materiais"
    assert tipos["tipos-documento"]["modulo"] == "financeiro"
    assert tipos["tipos-documento"]["campo_chave"] == "CODCOLIGADA,CODTDO"
    assert tipos["series"]["sugestoes"]


def test_tipos_novos_com_o_dataserver_informado():
    tipos = {t["chave"]: t for t in client.get("/api/cadastros/tipos").json()}
    esperado = {
        "tributos": ("fiscal", "FisTributoData"),
        "locais-estoque": ("materiais", "EstLOCData"),
        "grupos-patrimonio": ("patrimonio", "PatGrupoPatrimonioData"),
    }
    for chave, (modulo, dataserver) in esperado.items():
        assert tipos[chave]["modulo"] == modulo
        assert tipos[chave]["dataserver"] == dataserver
        assert tipos[chave]["dataserver_confirmado"] is True
        assert tipos[chave]["sugestoes"]
    assert tipos["series"]["dataserver_confirmado"] is False
    # Filtro de coligada da tela de envio: começa na 1 em todas as bibliotecas
    assert all(t["coligada"] == "1" for t in tipos.values())
    assert tipos["locais-estoque"]["campo_chave"] == "CODCOLIGADA,CODFILIAL,CODLOC"
    # Sem a chave conferida: o envio usa o "id" do GET
    assert tipos["tributos"]["campo_chave"] == "" and tipos["grupos-patrimonio"]["campo_chave"] == ""


def test_tipo_desconhecido_404():
    assert client.get("/api/cadastros/nada/listar").status_code == 404
    assert _enviar("nada", [{"A": 1}]).status_code == 404


def test_higienizar_tira_auditoria_e_email_inclusive_nas_filhas():
    reg, mexidos = cj.higienizar({
        "CODTDO": "X", "RECCREATEDBY": "fulano", "EMAIL": "a@b.com",
        "FILHAS": [{"RECMODIFIEDBY": "ciclano", "VALOR": 1}],
    })
    assert reg == {"CODTDO": "X", "EMAIL": None, "FILHAS": [{"VALOR": 1}]}
    assert mexidos == 3


def test_classificacoes_limpas_sem_repetir():
    assert cj.limpar_classificacoes([" A  pagar ", "a pagar", "", "Boleto|PIX"]) == ["A pagar", "Boleto/PIX"]
    assert cj.ler_classificacoes(cj.gravar_classificacoes(["X", "Y"])) == ["X", "Y"]
    assert cj.gravar_classificacoes([]) is None


def test_enviar_listar_usar_editar_excluir():
    r = _enviar("tipos-documento", [_tdo("DUP", "Duplicata"), _tdo("BOL", "Boleto bancário")], ["A receber"])
    assert r.status_code == 200, r.text
    corpo = r.json()
    assert [a["codigo"] for a in corpo["adicionados"]] == ["DUP", "BOL"]
    assert corpo["campos_limpos"] == 4

    # Mesmo JSON de novo: não duplica (a auditoria diferente não conta, ela sai antes).
    r2 = _enviar("tipos-documento", [_tdo("DUP", "Duplicata", RECCREATEDBY="outro")])
    assert r2.json()["adicionados"] == [] and len(r2.json()["repetidos"]) == 1

    lista = client.get("/api/cadastros/tipos-documento/listar").json()
    assert lista["total_geral"] == 2
    assert lista["classificacoes"] == [{"nome": "A receber", "total": 2}]
    dup = next(x for x in lista["registros"] if x["codigo"] == "DUP")
    assert dup["nome"] == "Duplicata" and dup["codcoligada"] == 1

    # Pesquisa sem acento e por classificação
    assert client.get("/api/cadastros/tipos-documento/listar", params={"q": "bancario"}).json()["total"] == 1
    assert client.get("/api/cadastros/tipos-documento/listar", params={"classificacao": "A pagar"}).json()["total"] == 0

    # Não aparece na outra biblioteca
    assert client.get("/api/cadastros/series/listar").json()["total_geral"] == 0

    # JSON para o envio, na ordem pedida, sem auditoria
    ids = [x["id"] for x in lista["registros"]]
    regs = client.get("/api/cadastros/tipos-documento/registros", params={"ids": ",".join(map(str, reversed(ids)))}).json()["registros"]
    assert [x["CODTDO"] for x in regs] == [x["codigo"] for x in reversed(lista["registros"])]
    assert all("RECCREATEDBY" not in x for x in regs)

    # Classificar e descrever
    p = client.patch(f"/api/cadastros/tipos-documento/{dup['id']}", json={"descricao": "Usada no contas a receber", "classificacoes": ["A receber", "Duplicata"]})
    assert p.status_code == 200 and p.json()["classificacoes"] == ["A receber", "Duplicata"]
    det = client.get(f"/api/cadastros/tipos-documento/{dup['id']}").json()
    assert det["descricao"] == "Usada no contas a receber" and det["registro"]["CODTDO"] == "DUP"
    assert client.get("/api/cadastros/tipos-documento/listar", params={"classificacao": "Duplicata"}).json()["total"] == 1

    # Excluir (reversível) e a contagem do módulo acompanha
    modulos = {m["chave"]: m["bibliotecas"] for m in client.get("/api/modulos").json()}
    assert modulos["financeiro"]["tipos-documento"] == 2 and modulos["materiais"]["tipos-documento"] == 0
    assert client.delete(f"/api/cadastros/tipos-documento/{dup['id']}").status_code == 200
    assert client.get("/api/cadastros/tipos-documento/listar").json()["total_geral"] == 1
    assert client.get("/api/cadastros/tipos-documento/registros", params={"ids": str(dup["id"])}).status_code == 404


def test_series_sem_classificacao_e_codigo():
    r = _enviar("series", [{"id": "1$_$NF1", "CODCOLIGADA": 1, "SERIE": "NF1", "DESCRICAO": "Nota de saída"}])
    assert r.status_code == 200 and r.json()["adicionados"][0]["codigo"] == "NF1"
    lista = client.get("/api/cadastros/series/listar").json()
    assert lista["sem_classificacao"] == 1
    assert client.get("/api/cadastros/series/listar", params={"classificacao": "__sem__"}).json()["total"] == 1


def test_enviar_vazio_ou_invalido():
    assert _enviar("series", []).status_code == 400
    assert _enviar("series", ["texto", 1, {}]).status_code == 400
    assert client.get("/api/cadastros/series/registros", params={"ids": "a"}).status_code == 400


def test_local_de_estoque_tem_a_filial_no_codigo():
    locais = [
        {"id": "1$_$1$_$01.001", "CODCOLIGADA": 1, "CODFILIAL": 1, "CODLOC": "01.001", "NOME": "Almoxarifado central"},
        {"id": "1$_$2$_$01.001", "CODCOLIGADA": 1, "CODFILIAL": 2, "CODLOC": "01.001", "NOME": "Almoxarifado filial 2"},
    ]
    r = _enviar("locais-estoque", locais, ["Almoxarifado"])
    assert r.status_code == 200
    assert [a["codigo"] for a in r.json()["adicionados"]] == ["1/01.001", "2/01.001"]
    lista = client.get("/api/cadastros/locais-estoque/listar", params={"q": "filial 2"}).json()
    assert lista["total"] == 1 and lista["registros"][0]["codcoligada"] == 1
    modulos = {m["chave"]: m["bibliotecas"] for m in client.get("/api/modulos").json()}
    assert modulos["materiais"]["locais-estoque"] == 2 and modulos["fiscal"]["locais-estoque"] == 0


def test_tributo_e_grupo_de_patrimonio_usam_o_codigo_ou_o_id():
    r = _enviar("tributos", [
        {"id": "1$_$ICMS", "CODCOLIGADA": 1, "CODTRIBUTO": "ICMS", "DESCRICAO": "ICMS próprio", "RECCREATEDBY": "x"},
        {"id": "1$_$99", "CODCOLIGADA": 1, "DESCRICAO": "Sem código conhecido"},
    ], ["Estadual"])
    assert [a["codigo"] for a in r.json()["adicionados"]] == ["ICMS", "1$_$99"]
    assert r.json()["campos_limpos"] == 1
    regs = client.get("/api/cadastros/tributos/registros", params={"ids": str(r.json()["adicionados"][0]["id"])}).json()
    assert "RECCREATEDBY" not in regs["registros"][0]

    r = _enviar("grupos-patrimonio", [{"CODCOLIGADA": 1, "CODGRUPOPATRIMONIO": "0001", "DESCRICAO": "Veículos"}])
    assert r.json()["adicionados"][0]["codigo"] == "0001"
    modulos = {m["chave"]: m["bibliotecas"] for m in client.get("/api/modulos").json()}
    assert modulos["patrimonio"]["grupos-patrimonio"] == 1 and modulos["fiscal"]["tributos"] == 2


def test_filtro_de_coligada_na_biblioteca():
    regs = [
        {"CODCOLIGADA": 1, "CODTRIBUTO": "ICMSCOL1", "DESCRICAO": "ICMS coligada 1"},
        {"CODCOLIGADA": 3, "CODTRIBUTO": "ICMSCOL3", "DESCRICAO": "ICMS coligada 3"},
        {"CODCOLIGADA": 3, "CODTRIBUTO": "ISSCOL3", "DESCRICAO": "ISS coligada 3"},
        {"CODTRIBUTO": "SEMCOL", "DESCRICAO": "Sem coligada"},
    ]
    assert _enviar("tributos", regs).status_code == 200
    base = client.get("/api/cadastros/tributos/listar", params={"q": "coligada"}).json()
    contagem = {c["coligada"]: c["total"] for c in base["coligadas"]}
    assert contagem[1] == 1 and contagem[3] == 2 and contagem[None] == 1
    so3 = client.get("/api/cadastros/tributos/listar", params={"q": "coligada", "coligada": "3"}).json()
    assert so3["total"] == 2 and {r["codigo"] for r in so3["registros"]} == {"ICMSCOL3", "ISSCOL3"}
    sem = client.get("/api/cadastros/tributos/listar", params={"q": "coligada", "coligada": "__sem__"}).json()
    assert [r["codigo"] for r in sem["registros"]] == ["SEMCOL"]
    assert client.get("/api/cadastros/tributos/listar", params={"coligada": "x"}).status_code == 400
