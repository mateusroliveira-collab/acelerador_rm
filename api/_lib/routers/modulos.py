"""
Módulos do BackOffice e quanto cada biblioteca tem em cada um (para a navegação do site).
As contagens de fórmulas e enviados vêm do banco; sem banco, contam só as bases fixas.
"""

from collections import Counter

from fastapi import APIRouter

from .. import config
from .. import modulos as mod
from .. import parametros_gerais as pg
from ..db import SessionLocal
from ..models import FormulaTotvs, ParametroPersonalizado, XmlPersonalizado
from ..pesquisa_xml import indice_base_fixa

router = APIRouter(prefix="/api/modulos", tags=["modulos"])


def _contagens() -> dict[str, Counter]:
    parametros = Counter(m for a in pg.indice_base() for m in a.modulos)
    xmls = Counter(m for i in indice_base_fixa() for m in mod.do_grupo_xml(i.grupo))
    formulas: Counter = Counter()
    try:
        db = SessionLocal()
        try:
            for l in db.query(FormulaTotvs.aplicacao, FormulaTotvs.modulos).filter(FormulaTotvs.excluido.isnot(True)):
                formulas.update(mod.ler_lista(l.modulos) or mod.da_formula(l.aplicacao))
            for l in db.query(ParametroPersonalizado.codigo, ParametroPersonalizado.modulos).filter(
                ParametroPersonalizado.excluido.isnot(True)
            ):
                parametros.update(mod.ler_lista(l.modulos) or mod.do_parametro(l.codigo))
            for (grupo,) in db.query(XmlPersonalizado.grupo).filter(XmlPersonalizado.excluido.isnot(True)):
                if config.grupo_existe(grupo):
                    xmls.update(mod.do_grupo_xml(grupo))
        finally:
            db.close()
    except Exception:
        pass
    return {"parametros": parametros, "formulas": formulas, "xmls": xmls}


@router.get("")
def listar_modulos():
    """Os módulos, na ordem da navegação, com o total de itens de cada biblioteca."""
    c = _contagens()
    return [
        {**m, "bibliotecas": {nome: contagem.get(m["chave"], 0) for nome, contagem in c.items()}}
        for m in mod.todos()
    ]
