"""
Grupos do Dicionário de XMLs: os fixos (config.GRUPOS, com pasta em data/xml_base/) e os
criados pelos analistas (tabela grupo_xml), quando um XML enviado tem um código de grupo
que o dicionário ainda não tem (ex.: 5.2.02 -> grupo 5.2).
"""

from __future__ import annotations

import re

from sqlalchemy.exc import IntegrityError

from . import config
from .db import SessionLocal
from .models import GrupoXml

RE_GRUPO = re.compile(r"^\d{1,2}\.\d{1,2}$")


def _chave_ordem(codigo: str) -> tuple:
    return tuple(int(p) for p in codigo.split(".")) if RE_GRUPO.match(codigo) else (999, codigo)


def personalizados() -> dict[str, dict]:
    """Grupos criados pelos analistas ({} sem banco)."""
    try:
        db = SessionLocal()
        try:
            return {
                g.codigo: {"label": g.label or f"Movimentos do tipo {g.codigo}", "descricao": g.descricao}
                for g in db.query(GrupoXml).all()
                if g.codigo not in config.GRUPOS
            }
        finally:
            db.close()
    except Exception:
        return {}


def todos() -> dict[str, dict]:
    """Fixos primeiro (na ordem do config), depois os criados, em ordem de código."""
    fixos = {c: {"label": i["label"], "descricao": i.get("descricao"), "fixo": True} for c, i in config.GRUPOS.items()}
    criados = personalizados()
    return {
        **fixos,
        **{c: {**criados[c], "fixo": False} for c in sorted(criados, key=_chave_ordem)},
    }


def existe(grupo: str) -> bool:
    return grupo in config.GRUPOS or grupo in personalizados()


def criar_se_novo(grupo: str) -> bool:
    """
    Cria o grupo se ainda não existe. True = criou agora. ValueError se não for um código
    de grupo (dois números com ponto, ex.: 5.2).
    """
    if existe(grupo):
        return False
    if not RE_GRUPO.match(grupo or ""):
        raise ValueError(f"'{grupo}' não é um código de grupo de movimento (ex.: 5.2).")
    db = SessionLocal()
    try:
        db.add(GrupoXml(codigo=grupo, label=f"Movimentos do tipo {grupo}"))
        db.commit()
        return True
    except IntegrityError:  # outro envio criou ao mesmo tempo
        db.rollback()
        return False
    finally:
        db.close()
