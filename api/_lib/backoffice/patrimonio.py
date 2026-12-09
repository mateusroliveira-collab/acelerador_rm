"""
Interpretador da MIT 041 de Gestão Patrimonial.

Referência: o modelo de MIT 041 de Gestão Patrimonial da TOTVS (parâmetros gerais com a máscara
e o número do patrimônio, grupos, cenários de cálculo, operações - inclusão manual, integração
com compras, baixas, acréscimos, transferências -, depreciação e integração contábil, escopo).

Confere o que costuma dar problema na implantação: máscara x tamanho do número do bem, lote
contábil da depreciação, forma de cálculo (cota proporcional/integral), taxas por grupo e quem
contabiliza a aquisição (Patrimônio ou Compras).
"""

from __future__ import annotations

import re

from . import comum as c
from .documento import Documento, norm

MODULO = "patrimonio"
PRODUTO = "TOTVS Gestão Patrimonial"

SECOES = [
    c.SecaoEsperada("parametros", "Parâmetros gerais", (("parametros", "gerais"),), True, "parametros",
                    "Máscara do código do patrimônio, tamanho do número, código de barras e lote contábil."),
    c.SecaoEsperada("grupos", "Grupos de patrimônio", (("grupo",),), True, "grupos de contas",
                    "Grupos com as taxas de depreciação e os defaults contábeis."),
    c.SecaoEsperada("cenarios", "Cenários e cálculos", (("cenario",), ("calculo",)), True, "calculo",
                    "Cenário de cálculo (contábil/fiscal/gerencial), moeda e forma de cálculo (cota proporcional ou integral)."),
    c.SecaoEsperada("inclusao", "Inclusão manual de bens", (("inclusao",),), False, "inclusao manual"),
    c.SecaoEsperada("compras", "Integração com compras", (("integracao", "compras"),), False, "integracao com compras",
                    "Tipo de movimento de compra de imobilizado e o que vem da nota."),
    c.SecaoEsperada("baixas", "Baixas", (("baixa",),), False, "baixa de bens"),
    c.SecaoEsperada("acrescimos", "Acréscimos", (("acrescimo",),), False, ""),
    c.SecaoEsperada("transferencias", "Transferências", (("transferencia",),), False, "transferencia"),
    c.SecaoEsperada("depreciacao", "Depreciação e integração contábil",
                    (("depreciacao",), ("integrac", "contab")), True, "integracao contabil",
                    "Como a depreciação é calculada e contabilizada (evento contábil, lote, período)."),
    c.SecaoEsperada("integracoes", "Integrações entre sistemas", (("integrac", "sistemas"),), False),
    c.SecaoEsperada("escopo", "Descrição do subprocesso (escopo)", (("descricao", "sub"), ("escopo",)), True, "",
                    "Tabela com cada processo, opção (P/E) e escopo (S/N)."),
    c.SecaoEsperada("saidas", "Saídas do sistema", (("saidas",),), False),
    c.SecaoEsperada("aprovacao", "Aprovação", (("aprovacao",),), True),
]


def _niveis_descritos(texto: str) -> list[list[str]]:
    """Linhas "##.## - Sub Grupo" logo depois da máscara."""
    saida = []
    for l in texto.split("\n"):
        m = re.match(r"^\s*([#9][#9.\-/]*)\s*[-–]\s*(.+)$", l)
        if m:
            saida.append([m.group(1), m.group(2).strip()])
    return saida


def _grupos_listados(texto: str) -> list[str]:
    """Nomes de grupos listados depois de "grupos, conforme abaixo:" (linhas curtas, sem ponto)."""
    linhas = texto.split("\n")
    for i, l in enumerate(linhas):
        if re.search(r"(conforme abaixo|seguintes grupos|grupos abaixo)", l, re.I):
            grupos = []
            for x in linhas[i + 1 :]:
                x = x.strip()
                if not x or len(x) > 60 or x.endswith((".", ":")) or re.match(r"^\d", x):
                    break
                grupos.append(x)
            return grupos
    return []


def interpretar(doc: Documento) -> dict:
    r = c.Resultado(MODULO, PRODUTO)
    c.conferir_documento(doc, r)
    s = c.conferir_secoes(doc, r, SECOES)
    texto = doc.texto
    tn = doc.texto_norm

    # --- Parâmetros gerais -------------------------------------------------------------------
    par = doc.secao_com_filhas(s["parametros"]) or texto
    mascara = c.mascara_perto(par, "patrim") or c.mascara_perto(par)
    m_tam = re.search(r"(?:tamanho|n[uú]mero)[^\n]{0,60}?(\d{1,2})\s*d[ií]gitos", par, re.I) or re.search(
        r"(\d{1,2})\s*d[ií]gitos", par, re.I
    )
    tamanho = int(m_tam.group(1)) if m_tam else None
    m_lote = re.search(r"Lote\s+Cont[aá]bil[^\n.]{0,40}?(?:C[oó]digo)?\s*[=:nº°]*\s*(\d{1,6})", texto, re.I)
    barras = c.linha_com(par, "codigo de barras")
    cota = (
        "Cota proporcional" if "proporcional" in tn else "Cota integral" if re.search(r"cota (integral|cheia)", tn) else None
    )
    cenarios = sorted({m.capitalize() for m in re.findall(r"cen[aá]rio de c[aá]lculo (cont[aá]bil|fiscal|gerencial|societ[aá]rio)", texto, re.I)})
    moeda = re.search(r"moeda[^\n.]{0,30}?(Real \(R\$\)|R\$|D[oó]lar|US\$)", texto, re.I)
    aquisicao = c.frase_com(texto, "aquisic", "contabiliz")
    sistemas = c.sistemas_citados(texto)

    r.campos("Parâmetros gerais", [
        ("Máscara do patrimônio", mascara),
        ("Níveis da máscara", " · ".join(str(n) for n in c.niveis_da_mascara(mascara)) + " dígitos" if mascara else None),
        ("Tamanho do número do bem", f"{tamanho} dígitos" if tamanho else None),
        ("Código de barras", barras),
        ("Lote contábil (depreciação e ocorrências)", m_lote.group(1) if m_lote else None),
        ("Forma de cálculo", cota),
        ("Cenários de cálculo", ", ".join(cenarios) or None),
        ("Moeda do cenário", moeda.group(1) if moeda else None),
        ("Contabilização da aquisição", aquisicao),
        ("Integrado com", ", ".join(x for x in sistemas if x != "Patrimonial") or None),
    ])
    niveis = _niveis_descritos(par)
    if niveis:
        r.tabela("Estrutura do código do patrimônio", ["Máscara", "Significado"], niveis)

    grupos = _grupos_listados(doc.secao_com_filhas(s["grupos"]) or "")
    r.lista("Grupos de patrimônio citados", grupos)
    operacoes = [e.titulo for e in SECOES if e.chave in ("inclusao", "compras", "baixas", "acrescimos", "transferencias") and s[e.chave]]
    r.lista("Operações descritas", operacoes)

    # --- Conferências ------------------------------------------------------------------------
    onde_par = c.onde(s["parametros"])
    if not mascara:
        r.ponto("atencao", "Máscara do código do patrimônio não informada", "Ex.: ##.##.##### (grupo, subgrupo, número do bem).", onde_par)
    elif tamanho:
        niv = c.niveis_da_mascara(mascara)
        total, ultimo = sum(niv), niv[-1]
        if tamanho not in (total, ultimo):
            r.ponto(
                "erro",
                "Máscara e tamanho do número do patrimônio não batem",
                f"A máscara {mascara} tem {total} dígitos ({ultimo} no número do bem), mas o texto diz {tamanho} dígitos. "
                "Ajuste um dos dois antes de parametrizar (o RM gera o número pela máscara).",
                onde_par,
            )
    if not m_lote:
        r.ponto("atencao", "Lote contábil não informado", "Informe o lote em que a depreciação e as ocorrências (baixa, acréscimo, transferência) serão contabilizadas.", onde_par)
    if not cota:
        r.ponto("atencao", "Forma de cálculo da depreciação não informada", "Cota proporcional (a partir da data de aquisição) ou integral (mês cheio)?", c.onde(s["cenarios"]))
    if grupos and "taxa" not in norm(doc.secao_com_filhas(s["grupos"]) + doc.secao_com_filhas(s["cenarios"]) + doc.secao_com_filhas(s["depreciacao"])):
        r.ponto("atencao", "Taxas de depreciação dos grupos não citadas", "Cada grupo precisa da taxa (ou vida útil) de depreciação e das contas contábeis.", c.onde(s["grupos"]))
    if s["depreciacao"] and "Contábil" not in sistemas:
        r.ponto("atencao", "Depreciação contabilizada, mas a integração com o TOTVS Gestão Contábil não aparece", "", c.onde(s["depreciacao"]))
    if s["depreciacao"] and "evento" not in norm(doc.secao_com_filhas(s["depreciacao"])):
        r.ponto("info", "Evento contábil da depreciação não citado", "Liste os eventos contábeis (depreciação, baixa, acréscimo, transferência) e as contas.", c.onde(s["depreciacao"]))
    if s["compras"]:
        r.ponto(
            "info",
            "Aquisição pelo Compras: confira o tipo de movimento de imobilizado",
            "O tipo de movimento de compra de imobilizado (1.2.x) precisa estar marcado para integrar com o Patrimônio, "
            "e o produto precisa do grupo patrimonial. Veja os XMLs de Compras.",
            c.onde(s["compras"]),
        )
        if aquisicao and re.search(r"n[ãa]o\s+(?:\w+\s+)?contabiliz", aquisicao, re.I):
            r.ponto("info", "A aquisição não é contabilizada no Patrimônio", "Garanta que o evento contábil do tipo de movimento de compra de imobilizado faz o lançamento.", onde_par)

    c.ler_escopo(doc, r, s["escopo"])
    return r.para_dict()
