"""
Interpretadores da MIT 041 por módulo do BackOffice (Patrimônio, Fiscal, Financeiro, Contábil).

O documento é lido em memória e não é guardado (a MIT tem dados do cliente); o registro de uso
guarda só o módulo e as contagens.
"""

from fastapi import APIRouter, BackgroundTasks, File, HTTPException, UploadFile
from pydantic import BaseModel

from .. import backoffice as bo
from ..registro_uso import registrar_uso

router = APIRouter(prefix="/api/backoffice", tags=["backoffice"])


def _interpretador(modulo: str):
    m = bo.INTERPRETADORES.get(modulo)
    if m is None:
        raise HTTPException(
            status_code=404,
            detail=f"Não há interpretador de MIT 041 para '{modulo}'. Use: {', '.join(bo.INTERPRETADORES)}."
            " (Compras, Estoque e Faturamento: Hub MIT 41.)",
        )
    return m


def _responder(modulo: str, doc, tarefas: BackgroundTasks, origem: str) -> dict:
    resultado = _interpretador(modulo).interpretar(doc)
    resumo = resultado["resumo"]
    tarefas.add_task(
        registrar_uso, "interpretador-mit041", f"interpretar-{origem}",
        {"modulo": modulo, "erros": resumo["erros"], "atencoes": resumo["atencoes"], "secoes": resumo["secoes_encontradas"]},
    )
    return resultado


@router.get("/{modulo}/referencia")
def referencia(modulo: str):
    _interpretador(modulo)
    return bo.referencia(modulo)


class TextoMit(BaseModel):
    texto: str


@router.post("/{modulo}/interpretar")
def interpretar_texto(modulo: str, corpo: TextoMit, tarefas: BackgroundTasks):
    _interpretador(modulo)
    try:
        doc = bo.de_texto(corpo.texto)
    except bo.DocumentoInvalido as e:
        raise HTTPException(status_code=400, detail=str(e))
    return _responder(modulo, doc, tarefas, "texto")


@router.post("/{modulo}/interpretar-pdf")
async def interpretar_pdf(modulo: str, tarefas: BackgroundTasks, arquivo: UploadFile = File(...)):
    _interpretador(modulo)
    conteudo = await arquivo.read(bo.documento.LIMITE_BYTES + 1)
    try:
        doc = bo.ler_pdf(conteudo)
    except bo.DocumentoInvalido as e:
        raise HTTPException(status_code=400, detail=str(e))
    return _responder(modulo, doc, tarefas, "pdf")
