"""
Interpretador da MIT 041 de Gestão Financeira.

Referência: o modelo de MIT 041 de Gestão Financeira da TOTVS (cadastros funcionais - bancos,
meios de pagamento, tipos de documento, conta/caixa, classificação financeira, cliente/fornecedor,
natureza orçamentária -, contas a pagar e a receber com baixa, pagamento e cobrança eletrônica,
controle bancário e escopo).

Confere o que costuma dar problema: hierarquia da classificação financeira e da natureza
orçamentária (sintético que aceita lançamento, código fora da máscara, natureza do filho
diferente do pai), código de banco x nome (FEBRABAN) e o layout CNAB da integração bancária.
"""

from __future__ import annotations

import re

from . import comum as c
from .documento import Documento, norm

MODULO = "financeiro"
PRODUTO = "TOTVS Gestão Financeira"

SECOES = [
    c.SecaoEsperada("parametros", "Parâmetros gerais", (("parametros", "gerais"),), True, "opcoes gerais",
                    "Integrações com os outros módulos e as definições gerais do financeiro."),
    c.SecaoEsperada("bancos", "Bancos, agências e contas", (("banco",),), True, "conta caixa",
                    "Bancos (código FEBRABAN), agências e contas correntes."),
    c.SecaoEsperada("meios", "Meios de pagamento", (("meio", "pagamento"),), False, ""),
    c.SecaoEsperada("tipos_doc", "Tipos de documento", (("tipo", "documento"),), True, "",
                    "Tipos de documento com a classificação (adiantamento, devolução, previsão...)."),
    c.SecaoEsperada("conta_caixa", "Conta/caixa", (("conta", "caixa"),), True, "conta caixa"),
    c.SecaoEsperada("classificacao", "Classificação financeira", (("classificacao", "financeira"),), False, "tabelas opcionais"),
    c.SecaoEsperada("clifor", "Cliente/fornecedor", (("cliente", "fornecedor"),), True, "cliente fornecedor",
                    "Máscara do código, CPF/CNPJ obrigatório e único, cli/for global."),
    c.SecaoEsperada("natureza", "Natureza orçamentária/financeira", (("natureza",),), True, "",
                    "Máscara e estrutura (sintético/analítico, a pagar/a receber)."),
    c.SecaoEsperada("pagar", "Contas a pagar", (("contas", "pagar"),), True, "baixa a pagar",
                    "Origem dos lançamentos a pagar, baixa e controle de tributos."),
    c.SecaoEsperada("receber", "Contas a receber", (("contas", "receber"),), True, "baixa a receber",
                    "Origem dos lançamentos a receber e baixa."),
    c.SecaoEsperada("pagamento_eletronico", "Pagamento eletrônico (CNAB)", (("pagamento", "eletronico"),), False, "pagamento eletronico"),
    c.SecaoEsperada("cobranca", "Cobrança eletrônica (CNAB)", (("cobranca",),), False, "cobranca eletronica"),
    c.SecaoEsperada("extrato", "Controle bancário / extrato de caixa", (("extrato",), ("controle", "bancario")), True, "extrato de caixa"),
    c.SecaoEsperada("fluxo", "Fluxo de caixa", (("fluxo",),), False, ""),
    c.SecaoEsperada("escopo", "Descrição do subprocesso (escopo)", (("descricao", "sub"), ("escopo",)), True, "",
                    "Tabela com cada processo, opção (P/E) e escopo (S/N)."),
    c.SecaoEsperada("saidas", "Saídas do sistema", (("saidas",),), False),
    c.SecaoEsperada("aprovacao", "Aprovação", (("aprovacao",),), True),
]

# Código FEBRABAN -> palavra que precisa estar no nome do banco.
FEBRABAN = {
    "001": "brasil", "003": "amazonia", "004": "nordeste", "021": "banestes", "033": "santander", "037": "para",
    "041": "banrisul", "047": "banese", "070": "brb", "077": "inter", "085": "ailos", "104": "caixa", "136": "unicred",
    "208": "btg", "212": "original", "237": "bradesco", "246": "abc", "260": "nu", "318": "bmg", "336": "c6",
    "341": "itau", "389": "mercantil", "399": "hsbc", "422": "safra", "477": "citibank", "623": "pan",
    "633": "rendimento", "634": "triangulo", "655": "votorantim", "707": "daycoval", "745": "citibank",
    "748": "sicredi", "756": "sicoob",
}
_COD_HIERARQUICO = r"\d+(?:\.\d+)*"


def _linhas_regex(texto: str, padrao: str) -> list[tuple[str, ...]]:
    return [m.groups() for m in re.finditer(padrao, texto, re.M)]


def _da_tabela(doc: Documento, palavras: tuple[str, ...], minimo: int) -> list[list[str]]:
    linhas = []
    for grupo in doc.tabelas_com(*palavras):
        for l in grupo[1:]:
            cel = [x for x in l if x]
            if len(cel) >= minimo and re.fullmatch(_COD_HIERARQUICO, cel[0]):
                linhas.append(cel)
    return linhas


def _pai(codigo: str, codigos: set[str]) -> str | None:
    partes = codigo.split(".")
    for k in range(len(partes) - 1, 0, -1):
        p = ".".join(partes[:k])
        if p in codigos:
            return p
    return None


def _tem_filho(codigo: str, codigos: set[str]) -> bool:
    return any(x.startswith(codigo + ".") for x in codigos)


def interpretar(doc: Documento) -> dict:
    r = c.Resultado(MODULO, PRODUTO)
    c.conferir_documento(doc, r)
    s = c.conferir_secoes(doc, r, SECOES)
    texto = doc.texto
    sistemas = c.sistemas_citados(doc.secao_com_filhas(s["parametros"]) or texto)
    r.campos("Parâmetros gerais", [("Integrado com", ", ".join(x for x in sistemas if x != "Financeira") or None)])

    # --- Bancos e meios de pagamento -----------------------------------------------------------
    bancos = _linhas_regex(doc.secao_com_filhas(s["bancos"]), r"^(\d{3})\s+(\D.{2,80})$")
    r.tabela("Bancos", ["Código", "Banco"], [list(b) for b in bancos])
    for cod, nome in bancos:
        chave = FEBRABAN.get(cod)
        if chave and chave not in norm(nome):
            r.ponto("atencao", f"Código de banco não bate com o nome: {cod} {nome}", f"Pela FEBRABAN, {cod} não é esse banco. Confira antes de gerar CNAB.", c.onde(s["bancos"]))
    meios = _linhas_regex(doc.secao_com_filhas(s["meios"]), r"^(\d{2,3})\s+(\D.{2,60})$")
    r.tabela("Meios de pagamento", ["Código", "Meio"], [list(m) for m in meios])

    # --- Tipos de documento ------------------------------------------------------------------------
    tipos = [l[:3] for l in _da_tabela(doc, ("codigo", "classificacao"), 2)]
    if not tipos:
        tipos = [list(t) for t in _linhas_regex(
            doc.secao_com_filhas(s["tipos_doc"]),
            r"^(\d{2})\s+(.+?)\s+(Sem Classifica[çc][ãa]o|Adiantamento|Devolu[çc][ãa]o|Previs[ãa]o|Gera .+)$",
        )]
    r.tabela("Tipos de documento", ["Código", "Descrição", "Classificação"], [(t + ["", ""])[:3] for t in tipos])

    # --- Classificação financeira ----------------------------------------------------------------------
    classif = [l[:3] for l in _da_tabela(doc, ("permite",), 3)]
    if not classif:
        classif = [list(x) for x in _linhas_regex(doc.secao_com_filhas(s["classificacao"]), rf"^({_COD_HIERARQUICO})\s+(.+?)\s+(Sim|N[ãa]o)$")]
    r.tabela("Classificação financeira", ["Código", "Descrição", "Permite lançamento"], classif)
    codigos = {x[0] for x in classif}
    sinteticos_com_lanc = [f"{x[0]} {x[1]}" for x in classif if _tem_filho(x[0], codigos) and norm(x[2]) == "sim"]
    if sinteticos_com_lanc:
        r.ponto("erro", "Classificação sintética aceitando lançamento", "Só o último nível deve permitir lançamento: " + "; ".join(sinteticos_com_lanc[:8]), c.onde(s["classificacao"]))
    analiticos_sem = [f"{x[0]} {x[1]}" for x in classif if not _tem_filho(x[0], codigos) and norm(x[2]) == "nao"]
    if analiticos_sem:
        r.ponto("atencao", "Classificação do último nível sem permitir lançamento", "Ninguém vai conseguir usar: " + "; ".join(analiticos_sem[:8]), c.onde(s["classificacao"]))

    # --- Cliente/fornecedor ---------------------------------------------------------------------------
    cf = doc.secao_com_filhas(s["clifor"])
    params_cf = [
        list(x) for x in _linhas_regex(cf, r"^((?:Permite|Default|Usar|CPF|CNPJ|Cli)[^\n]{2,70}?)\s+(SIM|N[ÃA]O|Sim|N[ãa]o)$")
    ]
    mascara_cf = c.mascara_perto(cf, "codigo")
    if mascara_cf:
        params_cf.insert(0, ["Máscara do código", mascara_cf])
    r.tabela("Parâmetros do cliente/fornecedor", ["Parâmetro", "Valor"], params_cf)
    for p, v in params_cf:
        if re.match(r"(CPF|CNPJ) (Obrigat|[ÚU]nico)", p) and norm(v) == "nao":
            r.ponto("info", f"{p}: NÃO", "Sem essa trava o cadastro aceita duplicidade/sem documento; confirme com o cliente.", c.onde(s["clifor"]))

    # --- Natureza orçamentária -------------------------------------------------------------------------
    nat_texto = doc.secao_com_filhas(s["natureza"])
    mascara_nat = c.mascara_perto(nat_texto)
    naturezas = []
    for l in _da_tabela(doc, ("natureza", "sintetico"), 3):
        valores = [x for x in l[1:] if norm(x) in ("a receber", "a pagar", "ambos", "sintetico", "analitico")]
        descricao = next((x for x in l[1:] if x not in valores), "")
        nat = next((x for x in valores if norm(x) in ("a receber", "a pagar", "ambos")), "")
        tipo = next((x for x in valores if norm(x) in ("sintetico", "analitico")), "")
        naturezas.append([l[0], descricao, nat, tipo])
    if not naturezas:
        naturezas = [list(x) for x in _linhas_regex(
            nat_texto, rf"^({_COD_HIERARQUICO})\s+(.*?)\s*(A Receber|A Pagar|Ambos)\s+(Sint[ée]tico|Anal[íi]tico)$"
        )]
    r.campos("Natureza orçamentária/financeira", [("Máscara", mascara_nat), ("Itens listados", str(len(naturezas)) if naturezas else None)])
    r.tabela("Naturezas orçamentárias", ["Código", "Descrição", "Natureza", "Sintético/analítico"], naturezas)
    onde_nat = c.onde(s["natureza"])
    if s["natureza"] and not mascara_nat:
        r.ponto("atencao", "Máscara da natureza orçamentária não informada", "Ex.: #.##.###", onde_nat)
    cods_nat = {n[0] for n in naturezas}
    por_cod = {n[0]: n for n in naturezas}
    fora = [n[0] for n in naturezas if mascara_nat and not c.codigo_cabe_na_mascara(n[0], mascara_nat)]
    if fora:
        r.ponto("erro", "Natureza com código fora da máscara", f"Máscara {mascara_nat}: " + ", ".join(fora[:10]), onde_nat)
    folha_sintetica = [f"{n[0]} {n[1]}" for n in naturezas if norm(n[3]) == "sintetico" and not _tem_filho(n[0], cods_nat)]
    if folha_sintetica:
        r.ponto("atencao", "Natureza sintética sem itens abaixo", "Sintética não recebe lançamento; se é o último nível, deveria ser analítica: " + "; ".join(folha_sintetica[:6]), onde_nat)
    pai_analitico = [f"{n[0]} {n[1]}" for n in naturezas if norm(n[3]) == "analitico" and _tem_filho(n[0], cods_nat)]
    if pai_analitico:
        r.ponto("erro", "Natureza analítica com itens abaixo", "Quem tem filhos precisa ser sintética: " + "; ".join(pai_analitico[:6]), onde_nat)
    conflito = []
    for n in naturezas:
        p = _pai(n[0], cods_nat)
        if p and norm(por_cod[p][2]) not in ("ambos", "") and norm(n[2]) and norm(n[2]) != norm(por_cod[p][2]):
            conflito.append(f"{n[0]} ({n[2]}) abaixo de {p} ({por_cod[p][2]})")
    if conflito:
        r.ponto("atencao", "Natureza do item diferente da do grupo", "; ".join(conflito[:6]), onde_nat)
    if s["natureza"] and "classifica" in norm(s["natureza"].texto):
        r.ponto("atencao", "A seção de natureza orçamentária fala em \"classificação financeira\"", "Parece texto copiado da seção de classificação; revise o rótulo da tabela.", onde_nat)

    # --- Contas a pagar/receber e integração bancária ------------------------------------------------------
    pagar = doc.secao_com_filhas(s["pagar"])
    obrig = c.frase_com(pagar, "obrigatoriamente")
    r.campos("Contas a pagar e a receber", [
        ("Campos obrigatórios no lançamento", obrig),
        ("Tributos controlados no financeiro", ", ".join(x for x in ("IRRF", "INSS", "ISS", "PIS", "COFINS", "CSLL") if re.search(rf"\b{x}\b", pagar)) or None),
    ])
    bancario = " ".join(doc.secao_com_filhas(s[k]) for k in ("pagamento_eletronico", "cobranca"))
    layouts = sorted(set(re.findall(r"CNAB\s*(240|400)", bancario, re.I)))
    um_banco = re.search(r"\bUM\s+Layout\b.{0,80}?\bUM\s+banco", re.sub(r"\s+", " ", bancario), re.I)
    r.campos("Integração bancária", [
        ("Layouts citados", ", ".join(f"CNAB {x}" for x in layouts) or None),
        ("Limite do escopo", um_banco.group(0) if um_banco else None),
        ("Registro online de boletos", "citado" if re.search(r"registro on-?line", bancario, re.I) else None),
    ], nota="Valide os arquivos de remessa e retorno no Validador de CNAB.")
    if (s["pagamento_eletronico"] or s["cobranca"]) and not layouts:
        r.ponto("atencao", "Integração bancária sem o layout CNAB", "Informe o layout (CNAB 240 ou 400) e o banco de cada convênio.", c.onde(s["pagamento_eletronico"] or s["cobranca"]))
    if (s["pagamento_eletronico"] or s["cobranca"]) and not bancos:
        r.ponto("atencao", "Integração bancária sem os bancos", "Liste os bancos e convênios que terão remessa/retorno.", c.onde(s["bancos"]))
    if um_banco:
        r.ponto("info", "Escopo limita a integração bancária a um layout e um banco", "Outros bancos/layouts ficam fora do escopo: deixe isso claro com o cliente.", c.onde(s["cobranca"] or s["pagamento_eletronico"]))

    c.ler_escopo(doc, r, s["escopo"])
    repetidos: dict[str, list[dict]] = {}
    for e in r.escopo:
        repetidos.setdefault(norm(e["nome"]), []).append(e)
    duplicados = [
        f"{itens[0]['nome']} (itens {', '.join(i['item'] for i in itens)})" for nome, itens in repetidos.items() if nome and len(itens) > 1
    ]
    if duplicados:
        r.ponto("info", "Mesmo processo repetido no escopo", "Se é um de pagar e outro de receber, deixe o nome explícito: " + "; ".join(duplicados[:5]), c.onde(s["escopo"]))
    return r.para_dict()
