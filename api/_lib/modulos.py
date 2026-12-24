"""
Módulos do BackOffice (RM): a organização comum a todas as bibliotecas e interpretadores.

Cada biblioteca classifica o seu conteúdo por módulo a partir de um dado que já vem no
arquivo (código do parâmetro, letra da aplicação da fórmula, grupo do tipo de movimento),
e o analista pode corrigir. Um item pode pertencer a mais de um módulo.

Compras, Estoque e Faturamento são UM módulo ("materiais"), como no RM (um produto só:
parâmetros 04.xx, fórmulas da aplicação T, todos os grupos de tipo de movimento). As chaves
antigas compras/estoque/faturamento continuam aceitas e viram "materiais".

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
    Modulo("materiais", "Compras, Estoque e Faturamento", "TOTVS Gestão de Estoque, Compras e Faturamento",
           "Compras (solicitações, cotações, pedidos, NF de entrada), estoque (produtos, locais, "
           "requisições, transferências, lotes) e faturamento (pedidos de venda, NF de saída, NFS-e)."),
)

MODULOS: dict[str, Modulo] = {m.chave: m for m in _LISTA}
ORDEM = tuple(m.chave for m in _LISTA)

_MATERIAIS = ("materiais",)

# Chaves antigas (quando eram três módulos) -> chave atual. Ficam aceitas em filtros, envios e
# no que já foi gravado no banco ("compras,estoque,faturamento").
ANTIGAS = {"compras": "materiais", "estoque": "materiais", "faturamento": "materiais"}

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
GRUPO_MOVIMENTO = {"1": _MATERIAIS, "2": _MATERIAIS, "3": _MATERIAIS, "4": _MATERIAIS}


def normalizar(chave: str | None) -> str:
    """Chave atual de um módulo (as antigas compras/estoque/faturamento viram materiais)."""
    c = (chave or "").strip().lower()
    return ANTIGAS.get(c, c)


def existe(chave: str | None) -> bool:
    return bool(chave) and normalizar(chave) in MODULOS


def ordenar(chaves) -> list[str]:
    """Sem repetição e na ordem oficial; ignora chaves desconhecidas."""
    pedidas = {normalizar(c) for c in (chaves or ())}
    return [c for c in ORDEM if c in pedidas]


def do_parametro(codigo: str | None) -> list[str]:
    return list(PREFIXO_PARAMETRO.get((codigo or "")[:2], ()))


def da_formula(aplicacao: str | None) -> list[str]:
    return list(APLICACAO_FORMULA.get((aplicacao or "").strip().upper(), ()))


def do_grupo_xml(grupo: str | None) -> list[str]:
    """Todo grupo de tipo de movimento (1.1, 5.2...) é de Compras, Estoque e Faturamento."""
    inicio = (grupo or "")[:1]
    if not inicio.isdigit():
        return []
    return list(GRUPO_MOVIMENTO.get(inicio, _MATERIAIS))


def ler_lista(texto: str | None) -> list[str]:
    """'fiscal,contabil' (como fica no banco) -> ['fiscal', 'contabil'], só os válidos."""
    return ordenar(p.strip() for p in (texto or "").split(","))


def gravar_lista(chaves) -> str | None:
    lista = ordenar(chaves)
    return ",".join(lista) or None


def grupos_xml(modulo: str | None) -> set[str] | None:
    """Grupos de movimento (1.1, 2.2...) de um módulo; None = sem filtro."""
    if not modulo:
        return None
    modulo = normalizar(modulo)
    from . import grupos_xml  # evita import circular na carga dos módulos

    return {g for g in grupos_xml.todos() if modulo in do_grupo_xml(g)}


def todos() -> list[dict]:
    return [m.para_dict() for m in _LISTA]
