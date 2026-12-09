"""
Interpretador da MIT 041 de Gestão Fiscal.

Referência: o modelo de MIT 041 de Gestão Fiscal da TOTVS (parâmetros gerais com os
estabelecimentos, cadastro de filiais, de tributos e de naturezas fiscais - CFOP -, apuração de
cada imposto, obrigações acessórias e escopo).

Confere o que costuma dar problema: regime de PIS/COFINS x alíquotas citadas, tributo apurado
sem cadastro, retenções sem a obrigação que as declara (EFD-Reinf), DIRF (extinta),
estabelecimentos e naturezas analíticas.
"""

from __future__ import annotations

import re

from . import comum as c
from .documento import Documento, norm

MODULO = "fiscal"
PRODUTO = "TOTVS Gestão Fiscal"

SECOES = [
    c.SecaoEsperada("parametros", "Parâmetros gerais", (("parametros", "gerais"),), True, "parametros gerais",
                    "Estabelecimentos, regime tributário e as integrações com os outros módulos."),
    c.SecaoEsperada("filiais", "Filiais / estabelecimentos", (("filia",), ("estabelecimento",)), True, "filial matriz",
                    "Filiais que escrituram (com CNPJ/IE/IM se houver mais de uma)."),
    c.SecaoEsperada("tributos", "Cadastro de tributos", (("tributo",),), True, "tabela de tributos",
                    "Código, descrição, periodicidade e alíquota (ou onde o RM busca) de cada tributo."),
    c.SecaoEsperada("naturezas", "Naturezas fiscais (CFOP)", (("natureza",), ("cfop",)), True, "natureza de operacao",
                    "Naturezas analíticas usadas nas entradas e saídas."),
    c.SecaoEsperada("apuracao", "Apuração de impostos", (("apuracao",),), True, "regras de apuracao do",
                    "Como cada imposto é apurado: fato gerador, periodicidade, guia e integração com o financeiro."),
    c.SecaoEsperada("obrigacoes", "Obrigações acessórias", (("obrigac",),), True, "rotinas legais",
                    "Quais declarações o RM vai gerar (EFD Contribuições, EFD-Reinf, DCTFWeb, ECF...)."),
    c.SecaoEsperada("escopo", "Descrição do subprocesso (escopo)", (("descricao", "sub"), ("escopo",)), True, "",
                    "Tabela com cada processo, opção (P/E) e escopo (S/N)."),
    c.SecaoEsperada("saidas", "Saídas do sistema", (("saidas",),), False),
    c.SecaoEsperada("aprovacao", "Aprovação", (("aprovacao",),), True),
]

# Tributo -> como ele aparece no texto das apurações.
APURACOES = {
    "PIS/COFINS": r"\bPIS\b|\bCOFINS\b",
    "ISS": r"\bISS(?:QN)?\b",
    "IRRF": r"\bIRRF\b|imposto de renda retido",
    "INSS": r"\bINSS\b",
    "CSRF": r"\bCSRF\b|PIS/COFINS/CSLL",
    "ICMS": r"\bICMS\b",
    "IPI": r"\bIPI\b",
    "IRPJ/CSLL": r"\bIRPJ\b",
}
OBRIGACOES = {
    "EFD Contribuições": r"EFD[\s-]*Contribui",
    "EFD ICMS/IPI": r"EFD[\s-]*ICMS|SPED Fiscal",
    "EFD-Reinf": r"\bREINF\b",
    "DCTFWeb": r"DCTF\s*Web",
    "DCTF": r"\bDCTF\b(?!\s*Web)",
    "DIRF": r"\bDIRF\b",
    "ECF": r"\bECF\b",
    "ECD": r"\bECD\b",
    "GIA": r"\bGIA\b",
    "DeSTDA": r"DeSTDA",
    "eSocial": r"e-?Social",
    "Declarações municipais (ISS)": r"\bDMS\b|DES-?IF|declara[çc][ãa]o (?:eletr[ôo]nica )?(?:mensal )?de servi[çc]os",
}
_COD_TRIBUTO = re.compile(r"^[A-Z][A-Z0-9]{1,11}$")
_LINHA_TRIBUTO = re.compile(r"^([A-Z][A-Z0-9]{1,11})\s+(.+?)\s+(Mensal|Trimestral|Anual|Semestral|Di[áa]ria|Quinzenal)\s*(.*)$")


def _tributos(doc: Documento, secao_texto: str) -> list[list[str]]:
    linhas: list[list[str]] = []
    for grupo in doc.tabelas_com("codigo", "periodicidade"):
        for l in grupo[1:]:
            cel = [x for x in l if x]
            if not cel:
                continue
            if _COD_TRIBUTO.match(cel[0]) and len(cel) >= 3:
                linhas.append((cel + ["", "", "", ""])[:4])
            elif linhas:  # continuação da linha anterior (descrição/alíquota quebradas)
                if len(cel) >= 2:
                    linhas[-1][1] += " " + cel[0]
                    linhas[-1][3] += " " + cel[1]
                else:
                    linhas[-1][1] += " " + cel[0]
    if not linhas:
        for l in secao_texto.split("\n"):
            m = _LINHA_TRIBUTO.match(l.strip())
            if m:
                linhas.append([m.group(1), m.group(2), m.group(3), m.group(4)])
    return [[x.strip() for x in l] for l in linhas]


def _itens_marcados(texto: str, depois_de: str) -> list[str]:
    """Linhas de lista logo depois de um rótulo ("ENTRADA:", "Serão cadastradas as seguintes Filiais:")."""
    linhas = texto.split("\n")
    for i, l in enumerate(linhas):
        if re.search(depois_de, l, re.I):
            itens = []
            for x in linhas[i + 1 :]:
                x = x.strip()
                if not x and not itens:
                    continue  # linha em branco logo depois do rótulo (quebra de página)
                if not x or x.endswith(":") or len(x) > 90 or (x.endswith(".") and len(x) > 40):
                    break
                itens.append(x.rstrip(";."))
            return itens
    return []


def interpretar(doc: Documento) -> dict:
    r = c.Resultado(MODULO, PRODUTO)
    c.conferir_documento(doc, r)
    s = c.conferir_secoes(doc, r, SECOES)
    texto = doc.texto
    tn = doc.texto_norm

    # --- Estabelecimentos e regime -------------------------------------------------------------
    filiais = _itens_marcados(doc.secao_com_filhas(s["filiais"]) or texto, r"seguintes filiais|filiais:") or _itens_marcados(
        doc.secao_com_filhas(s["parametros"]), r"estabelecimentos"
    )
    regime_pis = (
        "Não cumulativo" if re.search(r"regime n[ãa]o[\s-]cumulativo", texto, re.I)
        else "Cumulativo" if re.search(r"regime cumulativo", texto, re.I) else None
    )
    lucro = re.search(r"lucro (real|presumido|arbitrado)|simples nacional", texto, re.I)
    sistemas = c.sistemas_citados(texto)
    r.campos("Parâmetros gerais", [
        ("Estabelecimentos", "; ".join(filiais) or None),
        ("Regime de PIS/COFINS", regime_pis),
        ("Tributação do lucro", lucro.group(0).capitalize() if lucro else None),
        ("Integrado com", ", ".join(x for x in sistemas if x != "Fiscal") or None),
    ])

    # --- Tributos ------------------------------------------------------------------------------
    tributos = _tributos(doc, doc.secao_com_filhas(s["tributos"]))
    r.tabela("Tributos cadastrados", ["Código", "Descrição", "Periodicidade", "Alíquota ou onde buscar"], tributos)
    codigos = {t[0] for t in tributos}

    # --- Naturezas (CFOP) e movimentações ---------------------------------------------------------
    nat = doc.secao_com_filhas(s["naturezas"]) or ""
    analiticas = re.findall(r"^([1-7]\.\d{3}\.\d{2})\b", nat, re.M)
    sinteticas = re.findall(r"^([1-7]\.\d{3})\s", nat, re.M)
    entradas = _itens_marcados(nat, r"^\s*ENTRADAS?\s*:")
    saidas = _itens_marcados(nat, r"^\s*SA[ÍI]DAS?\s*:")
    r.campos("Naturezas fiscais (CFOP)", [
        ("Naturezas sintéticas listadas", str(len(sinteticas)) if sinteticas else None),
        ("Naturezas analíticas listadas", str(len(analiticas)) if analiticas else None),
        ("De entrada (1, 2, 3)", str(sum(1 for x in analiticas if x[0] in "123")) if analiticas else None),
        ("De saída (5, 6, 7)", str(sum(1 for x in analiticas if x[0] in "567")) if analiticas else None),
    ])
    r.lista("Movimentações de entrada escrituradas", entradas)
    r.lista("Movimentações de saída escrituradas", saidas)

    # --- Apurações e obrigações --------------------------------------------------------------------
    apur_secao = s["apuracao"]
    apur = doc.secao_com_filhas(apur_secao) or ""
    apurados = [nome for nome, padrao in APURACOES.items() if re.search(padrao, apur, re.I)]
    subtitulos = [x.titulo for x in doc.secoes if apur_secao and x.numero.startswith(apur_secao.numero + ".")]
    r.lista("Apurações descritas", subtitulos or apurados)
    obrig_texto = doc.secao_com_filhas(s["obrigacoes"]) or texto
    obrigacoes = [nome for nome, padrao in OBRIGACOES.items() if re.search(padrao, obrig_texto, re.I)]
    r.lista("Obrigações acessórias citadas", obrigacoes)

    # --- Conferências -------------------------------------------------------------------------------
    if not filiais:
        r.ponto("atencao", "Estabelecimentos não listados", "Liste as filiais que escrituram (código e nome).", c.onde(s["filiais"]))
    pis = doc.secao_com_filhas(next((x for x in doc.secoes if apur_secao and x.numero.startswith(apur_secao.numero + ".") and "pis" in x.chave), None))
    pis = pis or apur
    if regime_pis == "Cumulativo" and re.search(r"1,65\s*%|7,6\s*%", pis):
        r.ponto("erro", "Regime cumulativo com alíquotas do não cumulativo", "O texto da apuração cita 1,65%/7,6% (não cumulativo) com o regime cumulativo (0,65%/3%).", c.onde(apur_secao))
    if regime_pis == "Não cumulativo" and re.search(r"0,65\s*%|\b3\s*%", pis):
        r.ponto("erro", "Regime não cumulativo com alíquotas do cumulativo", "O texto da apuração cita 0,65%/3% (cumulativo) com o regime não cumulativo (1,65%/7,6%).", c.onde(apur_secao))
    if codigos and {"PISC", "PISNC"} <= codigos and regime_pis:
        r.ponto("info", "A base tem PIS/COFINS cumulativo e não cumulativo", f"O regime citado é {regime_pis.lower()}: confirme qual será usado nos tipos de movimento.", c.onde(s["tributos"]))
    if not regime_pis and ("PIS/COFINS" in apurados or any(x.startswith(("PIS", "COFINS")) for x in codigos)):
        r.ponto("atencao", "Regime de PIS/COFINS não informado", "Cumulativo (0,65%/3%) ou não cumulativo (1,65%/7,6%)?", c.onde(apur_secao))

    if codigos:
        sem_cadastro = []
        for nome in apurados:
            raiz = {"PIS/COFINS": "PIS", "IRPJ/CSLL": "IRPJ", "ISS": "ISS"}.get(nome, nome)
            if not any(cod.startswith(raiz) for cod in codigos):
                sem_cadastro.append(nome)
        if sem_cadastro:
            r.ponto("atencao", "Tributo apurado sem cadastro na tabela de tributos", ", ".join(sem_cadastro), c.onde(s["tributos"]))
        sem_apuracao = [cod for cod in ("ICMS", "IPI") if cod in codigos and cod not in apurados]
        if sem_apuracao:
            r.ponto("info", "Tributos cadastrados sem seção de apuração", f"{', '.join(sem_apuracao)}: confirme se a empresa apura ou se estão só na base.", c.onde(apur_secao))

    retencoes = [x for x in ("IRRF", "INSS", "CSRF") if x in apurados]
    if retencoes and "EFD-Reinf" not in obrigacoes:
        r.ponto(
            "atencao",
            "Retenções sem a EFD-Reinf nas obrigações",
            f"{', '.join(retencoes)} retidos são informados na EFD-Reinf (e os débitos na DCTFWeb). Inclua nas obrigações acessórias.",
            c.onde(s["obrigacoes"]),
        )
    if "DIRF" in obrigacoes:
        r.ponto(
            "atencao",
            "A MIT cita a DIRF",
            "A DIRF foi extinta: a partir do ano-calendário 2025 as informações vão pelo eSocial e pela EFD-Reinf. Confirme o período do projeto.",
            c.onde(s["obrigacoes"]),
        )
    if "DCTF" in obrigacoes and "DCTFWeb" not in obrigacoes:
        r.ponto("info", "DCTF citada sem a DCTFWeb", "Os débitos de retenções e previdenciários vão pela DCTFWeb; confirme o que será gerado.", c.onde(s["obrigacoes"]))
    if "ICMS" in apurados and "EFD ICMS/IPI" not in obrigacoes:
        r.ponto("atencao", "Apuração de ICMS sem a EFD ICMS/IPI", "Quem apura ICMS entrega a EFD ICMS/IPI (SPED Fiscal).", c.onde(s["obrigacoes"]))
    if s["naturezas"] and not analiticas:
        r.ponto("info", "Naturezas analíticas não listadas", "Se o cliente vai cadastrar as analíticas, deixe isso como responsabilidade dele na MIT.", c.onde(s["naturezas"]))
    if "10,00" not in tn and retencoes:
        r.ponto("info", "Limite de retenção não citado", "Retenções de IRRF/CSRF abaixo de R$ 10,00 não são retidas: confirme a regra no RM.", c.onde(apur_secao))

    c.ler_escopo(doc, r, s["escopo"])
    return r.para_dict()
