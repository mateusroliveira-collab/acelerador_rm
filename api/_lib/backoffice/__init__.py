"""
Interpretadores da MIT 041 de BackOffice, um por módulo (Patrimônio, Fiscal, Financeiro e
Contábil). Cada um tem a sua MIT de referência, as suas seções esperadas, o que extrair, o que
conferir e como apresentar; só a leitura do documento (documento.py) e o formato do resultado
(comum.py) são compartilhados. A MIT de materiais (Compras, Estoque e Faturamento) continua no
Hub MIT 41, que cruza com a biblioteca de XMLs de tipos de movimento.
"""

from . import contabil, financeiro, fiscal, patrimonio
from .documento import Documento, DocumentoInvalido, de_texto, ler_pdf

INTERPRETADORES = {
    patrimonio.MODULO: patrimonio,
    fiscal.MODULO: fiscal,
    financeiro.MODULO: financeiro,
    contabil.MODULO: contabil,
}


def referencia(modulo: str) -> dict:
    """O que o interpretador do módulo procura (para a tela mostrar antes do envio)."""
    m = INTERPRETADORES[modulo]
    return {
        "modulo": m.MODULO,
        "produto": m.PRODUTO,
        "secoes": [
            {"chave": e.chave, "titulo": e.titulo, "obrigatoria": e.obrigatoria, "explicacao": e.explicacao} for e in m.SECOES
        ],
        "o_que_confere": (m.__doc__ or "").strip().split("\n\n")[-1].replace("\n", " "),
    }


__all__ = ["INTERPRETADORES", "Documento", "DocumentoInvalido", "de_texto", "ler_pdf", "referencia"]
