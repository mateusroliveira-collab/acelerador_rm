"""
Interpretador da MIT 041 de Gestão Contábil.

Referência: o modelo de MIT 041 de Gestão Contábil da TOTVS (parâmetros gerais com o período
contábil, plano de contas, centro de custo / plano gerencial, histórico padrão, escrituração e
lotes, rotinas legais, eventos contábeis por tipo de movimento e por classificação financeira).

Confere o que costuma dar problema: períodos contábeis diferentes no mesmo documento, máscara do
centro de custo x níveis citados, tipo de movimento contábil sem evento ou lote, lote de estorno
fora do padrão, evento sem o detalhamento (ou sem partida de débito/crédito) e classificação
financeira do último nível sem evento de baixa.
"""

from __future__ import annotations

import re

from . import comum as c
from .documento import Documento, norm

MODULO = "contabil"
PRODUTO = "TOTVS Gestão Contábil"

SECOES = [
    c.SecaoEsperada("parametros", "Parâmetros gerais", (("parametros", "gerais"),), True, "periodo contabil",
                    "Período contábil e integrações com os outros módulos."),
    c.SecaoEsperada("plano", "Plano de contas contábil", (("plano", "contas", "contab"), ("plano", "contas")), True, "plano de contas",
                    "Máscara, grupos principais e como o plano será implantado."),
    c.SecaoEsperada("centro_custo", "Centro de custo / plano gerencial", (("centro", "custo"), ("gerencial",)), True, "centro de custo",
                    "Máscara, níveis e em qual nível há movimento."),
    c.SecaoEsperada("historico", "Histórico padrão", (("historico",),), False, "historico padrao"),
    c.SecaoEsperada("escrituracao", "Escrituração e lançamentos", (("escrituracao",), ("lancamento",)), True, "manutencao dos lancamentos",
                    "Saldo inicial, manutenção de lançamentos e lotes (lote zero e lotes dos módulos)."),
    c.SecaoEsperada("saldo_inicial", "Saldo inicial", (("saldo", "inicial"),), False, ""),
    c.SecaoEsperada("resultado", "Apuração do resultado", (("transferencia",), ("apuracao", "resultado"), ("encerramento",)), False, "periodo contabil"),
    c.SecaoEsperada("rotinas_legais", "Rotinas legais (ECD)", (("rotinas", "legais"), ("ecd",), ("sped",)), True, "sped contabil",
                    "ECD (SPED Contábil) e ECF: o que o RM vai gerar."),
    c.SecaoEsperada("relatorios", "Relatórios contábeis", (("relatorio",),), False, "impressao dos relatorios"),
    c.SecaoEsperada("eventos", "Eventos contábeis", (("evento",),), True, "lote contabil",
                    "Como cada módulo contabiliza (eventos, lotes, contas fixas x defaults)."),
    c.SecaoEsperada("eventos_materiais", "Contabilização de Estoque, Compras e Faturamento", (("estoque",), ("compras",)), False, ""),
    c.SecaoEsperada("eventos_financeiro", "Contabilização do Financeiro", (("contabiliza", "financeiro"), ("financeiro", "baixa")), False, ""),
    c.SecaoEsperada("escopo", "Descrição do subprocesso (escopo)", (("descricao", "sub"), ("escopo", "processo")), False, "",
                    "Tabela com cada processo, opção (P/E) e escopo (S/N)."),
    c.SecaoEsperada("saidas", "Saídas do sistema", (("saidas",),), False),
    c.SecaoEsperada("aprovacao", "Aprovação", (("aprovacao",),), True),
]

_TIPO_MOV = re.compile(r"^(?P<tipo>\d\.\d\.\d{2})\s*[–—-]\s*(?P<nome>.+?)(?:\s+(?P<sim>SIM|N[ÃA]O))?(?:\s+(?P<a>\d+))?(?:\s+(?P<b>\d+))?(?:\s+(?P<c>\d+))?\s*$")


def _tipos_de_movimento(doc: Documento, texto: str) -> list[dict]:
    linhas = []
    for grupo in doc.tabelas_com("tipo de movimento", "evento"):
        largura = len(grupo[0])
        for l in grupo[1:]:
            cel = [x for x in l if x]
            if not cel or not re.match(r"\d\.\d\.\d{2}", cel[0]):
                continue
            if largura == 5 and len(l) == 5:  # colunas alinhadas: tipo, contábil?, evento, lote inclusão, lote estorno
                tipo, sim, ev, li, le = l
            else:
                tipo, sim, *resto = cel + [""] * 5
                ev, li, le = resto[:3]
            linhas.append({"tipo": tipo, "contabil": norm(sim) == "sim", "marcado": bool(sim), "evento": ev, "lote_inclusao": li, "lote_estorno": le})
    if linhas:
        return linhas
    for l in texto.split("\n"):  # texto colado
        m = _TIPO_MOV.match(l.strip())
        if m and m.group("sim"):
            linhas.append({
                "tipo": f"{m.group('tipo')} - {m.group('nome')}", "contabil": norm(m.group("sim")) == "sim", "marcado": True,
                "evento": m.group("a") or "", "lote_inclusao": m.group("b") or "", "lote_estorno": m.group("c") or "",
            })
    return linhas


def _eventos_detalhados(texto: str) -> dict[str, dict]:
    """EVENTO: 1103 - Baixa de Estoque ... (com as partidas de débito e crédito)."""
    blocos = re.split(r"(?=EVENTO:\s*\d+)", texto)
    eventos = {}
    for b in blocos:
        m = re.match(r"EVENTO:\s*(\d+)\s*[–—-]\s*([^\n]+)", b)
        if not m:
            continue
        eventos[m.group(1)] = {
            "nome": m.group(2).strip(),
            "debito": bool(re.search(r"TIPO:\s*D[ÉE]BITO", b, re.I)),
            "credito": bool(re.search(r"TIPO:\s*CR[ÉE]DITO", b, re.I)),
        }
    return eventos


def _classificacoes_eventos(doc: Documento) -> list[list[str]]:
    linhas = []
    for grupo in doc.tabelas_com("classificacao", "evento"):
        for l in grupo[1:]:
            if not l or not re.match(r"\d", l[0] or ""):
                continue
            cel = (l + ["", ""])[:3] if len(l) == 3 else ([x for x in l if x] + ["", ""])[:3]
            linhas.append([x.strip() for x in cel])
    return linhas


def interpretar(doc: Documento) -> dict:
    r = c.Resultado(MODULO, PRODUTO)
    c.conferir_documento(doc, r)
    s = c.conferir_secoes(doc, r, SECOES)
    texto = doc.texto

    # --- Período contábil e integrações -------------------------------------------------------
    periodos = c.periodos(texto)
    sistemas = c.sistemas_citados(doc.secao_com_filhas(s["parametros"]) or texto)
    origem = re.search(r"(?:sistema|ERP)\s+([A-Z][\w-]{2,20})(?=[.,\s])", doc.secao_com_filhas(s["saldo_inicial"]) or "")
    r.campos("Parâmetros gerais", [
        ("Período(s) contábil(eis) citado(s)", "; ".join(f"{a} a {b}" for a, b in periodos) or None),
        ("Integrado com", ", ".join(x for x in sistemas if x != "Contábil") or None),
        ("Saldo inicial / histórico vindo de", origem.group(1) if origem else None),
    ])
    if len({p for p in periodos}) > 1:
        r.ponto(
            "erro",
            "Períodos contábeis diferentes no documento",
            "; ".join(f"{a} a {b}" for a, b in periodos) + ". Defina um período contábil só (os lançamentos precisam estar dentro dele).",
            c.onde(s["parametros"]),
        )
    if not periodos:
        r.ponto("atencao", "Período contábil não informado", "Informe início e fim do período contábil aberto.", c.onde(s["parametros"]))

    # --- Plano de contas -------------------------------------------------------------------------
    plano = doc.secao_com_filhas(s["plano"])
    mascara_plano = c.mascara_perto(plano)
    grupos = [f"{a} - {b.strip()}" for a, b in re.findall(r"^\s*(\d)\s*[–—-]\s*([A-ZÁÉÍÓÚÂÊÔÃÕÇ ]{3,40})$", plano, re.M)]
    rateio = c.frase_com(plano, "rateio")
    implantacao = c.frase_com(plano, "importa") or c.frase_com(plano, "inclusao manual")
    r.campos("Plano de contas", [
        ("Máscara", mascara_plano),
        ("Níveis da máscara", str(len(c.niveis_da_mascara(mascara_plano))) if mascara_plano else None),
        ("Grupos principais", "; ".join(grupos) or None),
        ("Contas com rateio gerencial", rateio),
        ("Implantação", implantacao),
    ])
    if s["plano"] and not mascara_plano:
        r.ponto("atencao", "Máscara do plano de contas não informada", "Ex.: #.#.##.##.####", c.onde(s["plano"]))

    # --- Centro de custo / plano gerencial ------------------------------------------------------------
    cc = doc.secao_com_filhas(s["centro_custo"])
    mascara_cc = c.mascara_perto(cc)
    niveis_citados = sorted({int(n) for n in re.findall(r"(\d)\s*[ºo°]\s*N[íi]vel", cc, re.I)})
    ultimo_mov = re.search(r"(?:movimenta[çc][ãa]o|lan[çc]amento)[^.]{0,60}?(?:[úu]ltimo n[íi]vel|(\d)\s*[ºo°]\s*N[íi]vel)", cc, re.I)
    r.campos("Centro de custo / plano gerencial", [
        ("Máscara", mascara_cc),
        ("Níveis da máscara", str(len(c.niveis_da_mascara(mascara_cc))) if mascara_cc else None),
        ("Níveis citados no texto", ", ".join(f"{n}º" for n in niveis_citados) or None),
        ("Movimento", ultimo_mov.group(0) if ultimo_mov else None),
    ])
    if mascara_cc and niveis_citados and max(niveis_citados) > len(c.niveis_da_mascara(mascara_cc)):
        r.ponto(
            "erro",
            "Máscara do centro de custo com menos níveis do que o texto cita",
            f"A máscara {mascara_cc} tem {len(c.niveis_da_mascara(mascara_cc))} nível(is), mas o texto fala em {max(niveis_citados)}º nível.",
            c.onde(s["centro_custo"]),
        )
    if s["centro_custo"] and not mascara_cc:
        r.ponto("atencao", "Máscara do centro de custo não informada", "", c.onde(s["centro_custo"]))

    # --- Histórico padrão e lotes ------------------------------------------------------------------------
    hist = doc.secao_com_filhas(s["historico"])
    qtd_hist = re.search(r"(\d+)\s+hist[óo]ricos", hist, re.I)
    r.campos("Histórico padrão e lotes", [
        ("Máscara do histórico", c.mascara_perto(hist)),
        ("Históricos já na base", qtd_hist.group(1) if qtd_hist else None),
        ("Lote zero (oficial)", "citado" if re.search(r"lote zero", texto, re.I) else None),
    ])

    # --- Eventos: Estoque, Compras e Faturamento ----------------------------------------------------------------
    ev_mat_texto = doc.secao_com_filhas(s["eventos_materiais"]) or doc.secao_com_filhas(s["eventos"])
    tipos = _tipos_de_movimento(doc, ev_mat_texto)
    detalhados = _eventos_detalhados(doc.secao_com_filhas(s["eventos"]) or texto)
    r.tabela(
        "Tipos de movimento e eventos contábeis",
        ["Tipo de movimento", "Contábil?", "Evento", "Lote inclusão", "Lote estorno"],
        [[t["tipo"], "SIM" if t["contabil"] else ("NÃO" if t["marcado"] else ""), t["evento"], t["lote_inclusao"], t["lote_estorno"]] for t in tipos],
    )
    onde_ev = c.onde(s["eventos_materiais"] or s["eventos"])
    sem_evento = [t["tipo"] for t in tipos if t["contabil"] and not t["evento"]]
    if sem_evento:
        r.ponto("erro", "Tipo de movimento contábil sem evento", "Marcado como SIM, mas sem evento contábil: " + "; ".join(sem_evento[:8]), onde_ev)
    sem_lote = [t["tipo"] for t in tipos if t["contabil"] and t["evento"] and (not t["lote_inclusao"] or not t["lote_estorno"])]
    if sem_lote:
        r.ponto("atencao", "Tipo de movimento contábil sem lote de inclusão ou de estorno", "; ".join(sem_lote[:8]), onde_ev)
    nao_com_evento = [t["tipo"] for t in tipos if not t["contabil"] and t["marcado"] and t["evento"]]
    if nao_com_evento:
        r.ponto("atencao", "Tipo de movimento marcado NÃO, mas com evento", "; ".join(nao_com_evento[:8]), onde_ev)
    fora_padrao = [
        f"{t['tipo']} (inclusão {t['lote_inclusao']}, estorno {t['lote_estorno']})"
        for t in tipos
        if t["lote_inclusao"] and t["lote_estorno"] and t["lote_estorno"] != "9" + t["lote_inclusao"]
    ]
    if fora_padrao and len(fora_padrao) < len([t for t in tipos if t["lote_estorno"]]):
        r.ponto("info", "Lote de estorno fora do padrão do documento", "Nos outros, estorno = 9 + lote de inclusão: " + "; ".join(fora_padrao[:6]), onde_ev)
    if not tipos and s["eventos_materiais"]:
        r.ponto("atencao", "Tabela de tipos de movimento x eventos não encontrada", "Liste cada tipo de movimento, se contabiliza, o evento e os lotes.", onde_ev)

    usados = {t["evento"] for t in tipos if t["contabil"] and t["evento"]}
    sem_detalhe = sorted(usados - set(detalhados), key=lambda x: int(x) if x.isdigit() else 0)
    if detalhados and sem_detalhe:
        r.ponto("atencao", "Eventos usados sem o detalhamento das partidas", "Eventos " + ", ".join(sem_detalhe[:12]) + " estão na tabela, mas não têm o quadro de débito/crédito.", onde_ev)
    partida_faltando = [f"{k} - {v['nome']}" for k, v in detalhados.items() if not (v["debito"] and v["credito"])]
    if partida_faltando:
        r.ponto("erro", "Evento sem partida de débito ou de crédito", "; ".join(partida_faltando[:8]), c.onde(s["eventos"]))
    r.lista("Eventos detalhados no documento", [f"{k} - {v['nome']}" for k, v in detalhados.items()])

    # --- Eventos: Financeiro ------------------------------------------------------------------------------------
    classif = _classificacoes_eventos(doc)
    r.tabela("Classificação financeira x eventos", ["Classificação financeira", "Evento de baixa", "Evento do extrato"], classif)
    analiticas_sem = [x[0] for x in classif if re.match(r"\d+\.\d+\.\d+", x[0]) and not x[1] and not x[2]]
    if analiticas_sem:
        r.ponto("atencao", "Classificação financeira do último nível sem evento", "A baixa não vai contabilizar: " + "; ".join(analiticas_sem[:8]), c.onde(s["eventos_financeiro"]))
    if s["eventos_financeiro"] and not classif:
        r.ponto("info", "Relação classificação financeira x evento não encontrada em tabela", "Confira se cada classificação tem o evento de baixa e de extrato.", c.onde(s["eventos_financeiro"]))

    c.ler_escopo(doc, r, s["escopo"])
    return r.para_dict()
