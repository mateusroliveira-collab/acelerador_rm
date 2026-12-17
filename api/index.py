"""
Entrypoint único da API na Vercel.
A Vercel empacota um app FastAPI inteiro como UMA função só -- por isso
existe só este arquivo de entrypoint. As rotas de cada módulo (xml,
cnab, registro online e logs) ficam organizadas em routers separados
dentro de api/_lib/routers/, e são registradas aqui.
"""
from fastapi import FastAPI
from ._lib.routers.xml import router as xml_router
from ._lib.routers.cnab import router as cnab_router
from ._lib.routers.registro_online_boleto import router as registro_online_router
from ._lib.routers.registro_online_caixa import router as registro_online_caixa_router
from ._lib.routers.log import router as log_router
from ._lib.routers.dataserver import router as dataserver_router
from ._lib.routers.formulas import router as formulas_router
from ._lib.routers.parametros import router as parametros_router
from ._lib.routers.modulos import router as modulos_router
from ._lib.routers.backoffice import router as backoffice_router
from ._lib.routers.cadastros import router as cadastros_router
from ._lib.db import criar_tabelas

app = FastAPI(title="Ferramentas RM")

# Registro de todas as rotas modularizadas da aplicação
app.include_router(xml_router)
app.include_router(cnab_router)
app.include_router(registro_online_router)
app.include_router(registro_online_caixa_router)
app.include_router(log_router)
app.include_router(formulas_router)
app.include_router(parametros_router)
app.include_router(modulos_router)
app.include_router(backoffice_router)
app.include_router(cadastros_router)
# Gerador de DataServer: versão canônica /api/v1 + alias /api (compatibilidade)
app.include_router(dataserver_router, prefix="/api/v1")
app.include_router(dataserver_router, prefix="/api", include_in_schema=False)

# Garante que as tabelas existem no banco de dados.
# Se o banco estiver indisponível na inicialização, não derruba o app.
try:
    criar_tabelas()
except Exception:
    pass


@app.get("/api/health")
def health():
    """Rota simples pra confirmar que a API está no ar."""
    return {"status": "ok"}