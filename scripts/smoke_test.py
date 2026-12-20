"""
Smoke test: importa a API inteira (um erro de import derruba a função única
da Vercel) e exercita as rotas principais de XML.

Uso: python scripts/smoke_test.py   (sai com código != 0 se algo falhar)
"""
import os
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
# Banco descartável: nunca toca o dev.db nem o Neon durante o teste.
os.environ.pop("VERCEL", None)
for _v in ("DATABASE_URL", "POSTGRES_URL", "POSTGRES_PRISMA_URL", "DATABASE_URL_UNPOOLED", "PGHOST"):
    os.environ.pop(_v, None)
os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mkdtemp()}/smoke.db"

from fastapi.testclient import TestClient  # noqa: E402

from api.index import app  # noqa: E402  (falha aqui = erro de import em produção)

client = TestClient(app)
falhas = []


def checar(nome, condicao):
    print(("OK    " if condicao else "FALHA ") + nome)
    if not condicao:
        falhas.append(nome)


r = client.get("/api/health")
checar("GET /api/health", r.status_code == 200)

r = client.get("/api/xml/grupos")
checar("GET /api/xml/grupos", r.status_code == 200 and len(r.json()) >= 6)

r = client.get("/api/xml/buscar", params={"grupo": "1.1"})
checar("GET /api/xml/buscar", r.status_code == 200 and len(r.json()["arquivos"]) > 0)

r = client.get("/api/xml/pesquisar", params={"q": "1.1.01"})
checar("GET /api/xml/pesquisar (código)", r.status_code == 200 and r.json()["total"] > 0)

r = client.get("/api/xml/pesquisar", params={"q": "requisicao"})
checar("GET /api/xml/pesquisar (sem acento)", r.status_code == 200 and r.json()["total"] > 0)

r = client.get("/api/xml/pesquisar", params={"q": ""})
checar("GET /api/xml/pesquisar (vazio)", r.status_code == 200 and r.json()["total"] == 0)

_primeiro = client.get("/api/xml/buscar", params={"grupo": "1.2"}).json()["arquivos"][0]["nome"]
r = client.get("/api/xml/regra", params={"grupo": "1.2", "arquivo": _primeiro})
checar("GET /api/xml/regra (índice de regras)", r.status_code == 200 and len(r.json()["regra"]["resumo"]) > 0)

r = client.post("/api/xml/analisar-mit41", json={"texto": (
    "[INICIO_MOVIMENTO]\nNOME_MOVIMENTO=Baixa de Estoque\n"
    "EFEITO_ESTOQUE=Diminui o saldo atual de estoque\n[FIM_MOVIMENTO]"
)})
checar("POST /api/xml/analisar-mit41", r.status_code == 200 and r.json()["resumo"]["total"] == 1
       and len(r.json()["movimentos"][0]["candidatos"]) > 0)

texto_mit41 = "[INICIO_MOVIMENTO]\nNOME_MOVIMENTO=Baixa de Estoque\n[FIM_MOVIMENTO]"
r = client.post("/api/xml/sugerir-grupo", json={"texto": texto_mit41})
checar("POST /api/xml/sugerir-grupo", r.status_code == 200 and r.json()["movimentos"][0]["sugestoes"][0]["grupo"] == "4.1")

r = client.get("/api/dataserver/modulos")
checar("GET /api/dataserver/modulos", r.status_code == 200 and r.json()[0]["dataserver"] == "GlbUsuarioData")

r = client.post("/api/dataserver/glb-usuario/gerar", json={"operacao": "incluir", "valores": {
    "CODUSUARIO": "teste.smoke", "CODACESSO": "Acesso01", "DATAINICIO": "2026-01-01"}})
checar("POST /api/dataserver/glb-usuario/gerar", r.status_code == 200 and r.json()["payload"]["STATUS"] == 1)

texto_lote = "\n".join([
    "CODUSUARIO;CODACESSO;DATAINICIO",
    "teste.um;Acesso01;01/01/2026",
    "teste.dois;Acesso01;01/01/2026",
])
r = client.post("/api/dataserver/glb-usuario/lote", json={"operacao": "incluir", "texto": texto_lote})
checar("POST /api/dataserver/glb-usuario/lote", r.status_code == 200 and r.json()["validos"] == 2)

r = client.get("/api/v1/dataserver/modulos")
checar("GET /api/v1/dataserver/modulos", r.status_code == 200 and r.json()[0]["versao_schema"] == "4")

r = client.get("/api/v1/dataserver/modulos")
checar("modulos traz planilha_modelo_url", r.status_code == 200 and "planilha_modelo_url" in r.json()[0])

r = client.get("/api/v1/dataserver/glb-usuario/modelo-xlsx")
checar("GET modelo-xlsx", r.status_code == 200 and r.content[:2] == b"PK")

r = client.post("/api/v1/dataserver/glb-usuario/lote-xlsx", files={"arquivo": ("modelo.xlsx", r.content)})
checar("POST lote-xlsx (modelo vazio recusado)", r.status_code == 400)

r = client.get("/api/dataserver/glb-usuario/modelo-csv")
checar("GET /api/dataserver/glb-usuario/modelo-csv", r.status_code == 200 and b"CODUSUARIO" in r.content)

# --- Módulos, bibliotecas e interpretadores MIT 041 ----------------------------------------
r = client.get("/api/modulos")
checar("GET /api/modulos", r.status_code == 200
       and [m["chave"] for m in r.json()] == ["patrimonio", "fiscal", "financeiro", "contabil", "materiais"])

r = client.get("/api/parametros/listar", params={"modulo": "fiscal"})
checar("GET /api/parametros/listar (módulo)", r.status_code == 200 and r.json()["total"] > 0)

_chave = r.json()["arquivos"][0]["chave"]
r = client.get("/api/parametros/resumo", params={"chave": _chave})
checar("GET /api/parametros/resumo (base fixa)", r.status_code == 200 and r.json()["total"] > 0)

r = client.get("/api/parametros/listar", params={"modulo": "estoque"})
checar("GET /api/parametros/listar (chave antiga vira materiais)", r.status_code == 200 and r.json()["total"] > 0)

r = client.get("/api/formulas/listar", params={"modulo": "materiais"})
checar("GET /api/formulas/listar (módulo)", r.status_code == 200 and "formulas" in r.json())

r = client.get("/api/xml/pesquisar", params={"q": "nota", "modulo": "materiais"})
checar("GET /api/xml/pesquisar (módulo)", r.status_code == 200 and r.json()["total"] > 0)

_mit = "1. Dados Gerais\nCliente fictício\n2. Parâmetros gerais\nTexto de teste do smoke.\n"
for _modulo in ("patrimonio", "fiscal", "financeiro", "contabil"):
    r = client.get(f"/api/backoffice/{_modulo}/referencia")
    checar(f"GET /api/backoffice/{_modulo}/referencia", r.status_code == 200 and len(r.json()["secoes"]) > 0)
    r = client.post(f"/api/backoffice/{_modulo}/interpretar", json={"texto": _mit})
    checar(f"POST /api/backoffice/{_modulo}/interpretar", r.status_code == 200 and "resumo" in r.json())

r = client.get("/api/backoffice/materiais/referencia")
checar("GET /api/backoffice/materiais/referencia (sem interpretador: 404)", r.status_code == 404)

# --- Bibliotecas de cadastros em JSON (só leitura: o smoke não grava na biblioteca) --------
_CADASTROS = {
    "series": "materiais", "tipos-documento": "financeiro", "tributos": "fiscal",
    "locais-estoque": "materiais", "grupos-patrimonio": "patrimonio",
}
r = client.get("/api/cadastros/tipos")
checar("GET /api/cadastros/tipos", r.status_code == 200
       and {t["chave"]: t["modulo"] for t in r.json()} == _CADASTROS)
for _tipo in _CADASTROS:
    r = client.get(f"/api/cadastros/{_tipo}/listar")
    checar(f"GET /api/cadastros/{_tipo}/listar", r.status_code == 200 and "registros" in r.json())

print()
if falhas:
    print(f"{len(falhas)} falha(s).")
    sys.exit(1)
print("Smoke test OK.")
