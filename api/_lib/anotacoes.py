"""
Cadastro do analista sobre itens da BASE FIXA das bibliotecas (nome, descrição, categoria e
módulos). A base fica no Git; o que o analista cadastra pelo site vai para a tabela
anotacao_biblioteca e vale por cima do arquivo. Sem banco, as bibliotecas funcionam sem
anotações.
"""

from __future__ import annotations

from dataclasses import dataclass

from . import modulos as mod
from .db import SessionLocal
from .models import AnotacaoBiblioteca

LIMITE_NOME = 255
LIMITE_CATEGORIA = 120
LIMITE_DESCRICAO = 2000


@dataclass(frozen=True)
class Anotacao:
    nome: str | None
    descricao: str | None
    categoria: str | None
    modulos: tuple[str, ...]


def _de_registro(r: AnotacaoBiblioteca) -> Anotacao:
    return Anotacao(r.nome or None, r.descricao or None, r.categoria or None, tuple(mod.ler_lista(r.modulos)))


def _chave_atual(chave: str) -> str:
    """Parâmetros anotados quando Estoque era um módulo à parte ("estoque/...") -> "materiais/..."."""
    return "materiais/" + chave[len("estoque/"):] if chave.startswith("estoque/") else chave


def todas(biblioteca: str) -> dict[str, Anotacao]:
    try:
        db = SessionLocal()
        try:
            registros = db.query(AnotacaoBiblioteca).filter(AnotacaoBiblioteca.biblioteca == biblioteca)
            return {_chave_atual(r.chave): _de_registro(r) for r in registros}
        finally:
            db.close()
    except Exception:
        return {}


def limpar(texto: str | None, limite: int) -> str | None:
    t = " ".join((texto or "").split()) if limite <= LIMITE_CATEGORIA else (texto or "").strip()
    return t[:limite] or None


def gravar(biblioteca: str, chave: str, nome: str | None, descricao: str | None, categoria: str | None, modulos) -> Anotacao:
    """Cria ou substitui a anotação (campo vazio = volta ao que vem do arquivo)."""
    db = SessionLocal()
    try:
        r = db.query(AnotacaoBiblioteca).filter_by(biblioteca=biblioteca, chave=chave).first()
        if r is None and chave.startswith("materiais/"):  # anotação antiga, de "estoque/..."
            r = db.query(AnotacaoBiblioteca).filter_by(biblioteca=biblioteca, chave="estoque/" + chave[len("materiais/"):]).first()
            if r is not None:
                r.chave = chave
        if r is None:
            r = AnotacaoBiblioteca(biblioteca=biblioteca, chave=chave)
            db.add(r)
        r.nome = limpar(nome, LIMITE_NOME)
        r.descricao = limpar(descricao, LIMITE_DESCRICAO)
        r.categoria = limpar(categoria, LIMITE_CATEGORIA)
        r.modulos = mod.gravar_lista(modulos)
        db.commit()
        return _de_registro(r)
    finally:
        db.close()
