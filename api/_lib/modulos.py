"""
Módulos do BackOffice (RM): a organização comum a todas as bibliotecas e interpretadores.

Cada biblioteca classifica o seu conteúdo por módulo a partir de um dado que já vem no
arquivo (código do parâmetro, letra da aplicação da fórmula, grupo do tipo de movimento),
e o analista pode corrigir. Um item pode pertencer a mais de um módulo: os parâmetros 04.xx
e as fórmulas da aplicação T são da Gestão de Estoque, Compras e Faturamento (três módulos).

Para incluir um módulo novo: acrescente em MODULOS (e, se houver, em PREFIXO_PARAMETRO /
APLICACAO_FORMULA / GRUPO_MOVIMENTO). Nada mais precisa mudar.
Lógica pura, sem banco.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Modulo:
    chave: str
    nome: str
    produto: str  # nome do produto TOTVS (como aparece na MIT e no RM)
    descricao: str

    def para_dict(self) -> dict:
        return {"chave": self.chave, "nome": self.nome, "produto": self.produto, "descricao": self.descricao}


_LISTA = (
    Modulo("patrimonio", "Patrimônio", "TOTVS Gestão Patrimonial",
           "Bens, grupos, cálculo de depreciação, baixas, acréscimos, transferências e integração contábil."),
    Modulo("fiscal", "Fiscal", "TOTVS Gestão Fiscal",
           "Tributos, naturezas (CFOP), escrituração, apuração de impostos, guias e obrigações acessórias."),
    Modulo("financeiro", "Financeiro", "TOTVS Gestão Financeira",
           "Contas a pagar e a receber, baixas, integração bancária, controle bancário e fluxo de caixa."),
    Modulo("contabil", "Contábil", "TOTVS Gestão Contábil",
           "Plano de contas, centro de custo, lançamentos, lotes, eventos contábeis e rotinas legais."),
    Modulo("compras", "Compras", "TOTVS Gestão de Estoque, Compras e Faturamento",
           "Solicitações, cotações, ordens de compra, contratos e notas fiscais de entrada."),
    Modulo("estoque", "Estoque", "TOTVS Gestão de Estoque, Compras e Faturamento",
           "Produtos, locais de estoque, requisições, transferências, ajustes e lotes."),
    Modulo("faturamento", "Faturamento", "TOTVS Gestão de Estoque, Compras e Faturamento",
           "Pedidos, notas fiscais de saída, NFS-e, devoluções e integração com o fiscal e o financeiro."),
)

MODULOS: dict[str, Modulo] = {m.chave: m for m in _LISTA}
ORDEM = tuple(m.chave for m in _LISTA)

_MATERIAIS = ("compras", "estoque", "faturamento")

# Código do parâmetro geral do RM (dois primeiros dígitos) -> módulos.
PREFIXO_PARAMETRO = {
    "01": ("contabil",),
    "02": ("financeiro",),
    "03": ("fiscal",),
    "04": _MATERIAIS,
    "05": ("patrimonio",),
}

# Letra da aplicação da fórmula (GFORMULA.APLICACAO) -> módulos.
APLICACAO_FORMULA = {
    "C": ("contabil",),
    "D": ("fiscal",),
    "F": ("financeiro",),
    "I": ("patrimonio",),
    "T": _MATERIAIS,
}

# Grupo do tipo de movimento (biblioteca de XMLs) -> módulo. 1.x compras, 2.x vendas,
# 3.x transferências e 4.x movimentações de estoque.
GRUPO_MOVIMENTO = {"1": ("compras",), "2": ("faturamento",), "3": ("estoque",), "4": ("estoque",)}


def existe(chave: str | None) -> bool:
    return bool(chave) and chave in MODULOS


def ordenar(chaves) -> list[str]:
    """Sem repetição e na ordem oficial; ignora chaves desconhecidas."""
    pedidas = set(chaves or ())
    return [c for c in ORDEM if c in pedidas]


def do_parametro(codigo: str | None) -> list[str]:
    return list(PREFIXO_PARAMETRO.get((codigo or "")[:2], ()))


def da_formula(aplicacao: str | None) -> list[str]:
    return list(APLICACAO_FORMULA.get((aplicacao or "").strip().upper(), ()))


def do_grupo_xml(grupo: str | None) -> list[str]:
    return list(GRUPO_MOVIMENTO.get((grupo or "")[:1], ()))


def ler_lista(texto: str | None) -> list[str]:
    """'compras,estoque' (como fica no banco) -> ['compras', 'estoque'], só os válidos."""
    return ordenar(p.strip() for p in (texto or "").split(","))


def gravar_lista(chaves) -> str | None:
    lista = ordenar(chaves)
    return ",".join(lista) or None


def grupos_xml(modulo: str | None) -> set[str] | None:
    """Grupos de movimento (1.1, 2.2...) de um módulo; None = sem filtro."""
    if not modulo:
        return None
    from . import config  # evita import circular na carga dos módulos

    return {g for g in config.GRUPOS if modulo in do_grupo_xml(g)}


def todos() -> list[dict]:
    return [m.para_dict() for m in _LISTA]
