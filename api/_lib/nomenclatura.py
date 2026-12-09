"""
Nomes amigáveis em português para arquivos de parametrização: corrige acentos, abreviações e
erros de digitação comuns nos nomes que os analistas dão aos arquivos ("Contab-inclusao a pagar"
-> "Contabilização da inclusão a pagar"; "Baixa 1" -> "Baixa (tela 1)").
Usado na carga da base fixa (scripts/montar_catalogo_parametros.py) e nos arquivos enviados.
Lógica pura.
"""

from __future__ import annotations

import re
import unicodedata

# Palavra (sem diferenciar maiúsculas) -> forma correta.
PALAVRAS = {
    "inclusao": "inclusão", "iinclusao": "inclusão", "calendario": "calendário", "eletronico": "eletrônico",
    "eletronica": "eletrônica", "bancaria": "bancária", "bancario": "bancário", "integracao": "integração",
    "contabil": "contábil", "contabeis": "contábeis", "historico": "histórico", "periodo": "período",
    "relaórios": "relatórios", "relatorios": "relatórios", "lançmentos": "lançamentos", "lancamento": "lançamento",
    "clinetes": "clientes", "cleintes": "clientes", "estrono": "estorno", "naturaza": "natureza",
    "classifcação": "classificação", "finaceira": "financeira", "fiananceiro": "financeiro",
    "diretorio": "diretório", "liquido": "líquido", "opcoes": "opções", "configuracoes": "configurações",
    "aprovacao": "aprovação", "retencoes": "retenções", "operacao": "operação", "operacoes": "operações",
    "orcamento": "orçamento", "orcamentaria": "orçamentária", "imobiliaria": "imobiliária",
    "inteligencia": "inteligência", "recorrencia": "recorrência", "conciliacao": "conciliação",
    "autenticacao": "autenticação", "inicializacao": "inicialização", "antecipacao": "antecipação",
    "situacao": "situação", "alteracao": "alteração", "geracao": "geração", "cobranca": "cobrança",
    "aplicacao": "aplicação", "apuracao": "apuração", "escrituracao": "escrituração", "transferencia": "transferência",
    "patrimonio": "patrimônio", "calculo": "cálculo", "automatico": "automático", "ocorrencias": "ocorrências",
    "municipio": "município", "tributos": "tributos", "manutencao": "manutenção", "conversao": "conversão",
    "impressao": "impressão", "padrao": "padrão", "numeracao": "numeração", "funcionario": "funcionário",
    "precos": "preços", "definicao": "definição", "definicoes": "definições", "orcamentaria-": "orçamentária -",
    "fianceiro": "financeiro", "intelegencia": "inteligência", "indentificação": "identificação",
    "indentificacao": "identificação", "classifição": "classificação", "classficação": "classificação",
    "classificalçao": "classificação", "opicionais": "opcionais", "especifico": "específico",
    "aliquota": "alíquota", "parametros": "parâmetros", "dop": "do", "taf": "TAF", "pis": "PIS", "avp": "AVP",
    "irrf": "IRRF", "inss": "INSS", "pf": "PF", "pj": "PJ", "tef": "TEF", "sped": "SPED", "ibge": "IBGE",
    "irpj": "IRPJ", "dapi": "DAPI", "mg": "MG", "icms": "ICMS", "ipi": "IPI", "cfop": "CFOP",
}

# Expressões inteiras (depois das palavras corrigidas). Ordem importa.
EXPRESSOES = (
    (r"\btabelas\s+cli\s*for\s+opcionais\b", "tabelas opcionais de cliente/fornecedor"),
    (r"\bcli\s*-?\s*for\s+opciona(?:l|is)\b", "cliente/fornecedor (campos opcionais)"),
    (r"\bcli\s*-?\s*for\b", "cliente/fornecedor"),
    (r"\bclientes?\s*-\s*fornecedor\b", "cliente/fornecedor"),
    (r"\bcliente\s+e\s+fornecedor\b", "cliente/fornecedor"),
    (r"\balfa\s+(?:opcionais|operacionais)\b", "campos alfanuméricos opcionais"),
    (r"\bcontab(?![a-zà-ú])\.?\s*-?\s*", "contabilização "),
    (r"\bcontábil\s+(?=inclus)", "contabilização da "),
    (r"\bregras\s+(?:de\s+)?apur(?:ação|a)?\s*\.?\s*(?:do\s+)?", "regras de apuração do "),
    (r"\blançamentos\s+contábil\b", "lançamento contábil"),
    (r"\bavaliação\s*-\s*", "avaliação de "),
    (r"\btabela\s+opcionais\b", "tabelas opcionais"),
    (r"\btransf\b", "transferência"),
    (r"\bvalores\s+defaults\b", "valores padrão"),
    (r"\bdiretório\s+(?:arq|arquivo)\s+temporário\b", "diretório de arquivos temporários"),
    (r"\be\s*-\s*commerce\b", "e-commerce"),
    (r"\boutros\s+d[ée]b\s*-\s*cr[ée]d(?:ito)?\b", "outros débitos e créditos"),
    (r"\bnatureza\s+(?:da\s+|de\s+)?opera[çc][ãa]o\b", "natureza de operação"),
    (r"\bdefini[çc][ãa]o de natureza or[çc]ament[áa]ria\s*-\s*financeira\b", "definição de natureza orçamentária/financeira"),
    (r"\bplano\s+contas\b", "plano de contas"),
    (r"\bguias?\s+de\s+recolhimento\b", "guias de recolhimento"),
)

# Ajustes finais (nome já revisado -> nome escolhido).
FINAIS = {
    "Contabilização da baixa": "Contabilização da baixa",
    "Contabilização lancamento": "Contabilização do lançamento",
    "Contabilização lançamento": "Contabilização do lançamento",
    "Contabilização inclusão": "Contabilização da inclusão",
    "Contabilização inclusão a pagar": "Contabilização da inclusão a pagar",
    "Contabilização inclusão receber": "Contabilização da inclusão a receber",
    "Contabilização baixa receber": "Contabilização da baixa a receber",
    "Contabilização baixa": "Contabilização da baixa",
    "Contabilização extrato": "Contabilização do extrato",
    "Contabilização do extrato": "Contabilização do extrato",
    "Contabilização financeiro": "Contabilização do financeiro",
    "Estorno contabilização baixa": "Estorno da contabilização da baixa",
    "Estorno contabilização inclusão": "Estorno da contabilização da inclusão",
    "Estorno contabilização inclusao": "Estorno da contabilização da inclusão",
    "Geração INSS": "Geração de INSS",
    "Geração IRRF": "Geração de IRRF",
    "Geração IRRF PJ": "Geração de IRRF PJ",
    "Geração IRRF - PF": "Geração de IRRF PF",
    "Geração do IRRF - PJ": "Geração de IRRF PJ",
    "IRRF - INSS": "IRRF e INSS",
    "Conta-financeiro": "Conta financeira",
    "Conta caixa": "Conta/caixa",
    "Integração labore": "Integração Labore",
    "Retorno bancária": "Retorno bancário",
    "Situação cliente/fornecedor": "Situação do cliente/fornecedor",
    "Situação dos clientes": "Situação dos clientes",
    "Classificação federal municipio": "Classificação federal por município",
    "Classificação federal município": "Classificação federal por município",
    "Classificação IBGE municipio": "Classificação IBGE do município",
    "Classificação IBGE município": "Classificação IBGE do município",
    "Diretório arq temporário": "Diretório de arquivos temporários",
    "Rotinas DAPI MG": "Rotinas DAPI (MG)",
    "Regras apura IRPJ": "Regras de apuração do IRPJ",
    "Filial matriz": "Filial matriz",
    "Grupo de contas": "Grupos de contas",
    "SPED contábil": "SPED Contábil",
    "Contabilização inclusão pagar": "Contabilização da inclusão a pagar",
    "Contabilização financeiro": "Contabilização do financeiro",
    "AVP": "Ajuste a valor presente (AVP)",
    "Lote AVP": "Lote do AVP",
    "Lote pagar": "Lote a pagar",
    "Lote receber": "Lote a receber",
    "Lote extrato": "Lote do extrato",
    "Lote aplicação financeira": "Lote da aplicação financeira",
    "Impressora cheque": "Impressora de cheque",
    "Integração faturamento": "Integração com o faturamento",
    "Integração compras": "Integração com compras",
    "Integração do TAF": "Integração com o TAF",
    "Integração contábil": "Integração contábil",
    "Específico transferência de controle": "Transferência de controle (específicos)",
    "Específicos baixa de bens": "Baixa de bens (específicos)",
    "Edita alíquota da DAPI": "Editar alíquota da DAPI",
    "Parâmetros gerais do fiscal": "Parâmetros gerais do fiscal",
    "Regras de apuração do PIS": "Regras de apuração do PIS",
    "Inteligência artificial": "Inteligência artificial",
    "Tabelas opcionais cliente/fornecedor": "Tabelas opcionais de cliente/fornecedor",
    "Tabelas opcionais do cliente/fornecedor": "Tabelas opcionais de cliente/fornecedor",
    "Tabelas cliente/fornecedor (campos opcionais)": "Tabelas opcionais de cliente/fornecedor",
    "Contabilização fiananceiro": "Contabilização do financeiro",
    "Contabilização fianceiro": "Contabilização do financeiro",
    "Contabilização inclusao a pagar": "Contabilização da inclusão a pagar",
    "Financeiro » integração contábil": "Integração contábil do financeiro",
    "Financeiro – integração contábil": "Integração contábil do financeiro",
    "Classificação federal do município": "Classificação federal por município",
}

CODIGO_DA_TELA = re.compile(r"^(?P<base>.*?)[\s_-]*(?P<n>\d)(?:\s*-\s*(?P<de>\d))?$")


def _sem_acento(t: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn")


def nome_revisado(arquivo: str) -> str:
    base = re.sub(r"\.xml$", "", arquivo, flags=re.I).strip()
    tela = ""
    m = CODIGO_DA_TELA.match(base)
    if m and m.group("base").strip():
        base = m.group("base").strip()
        tela = f" (tela {m.group('n')} de {m.group('de')})" if m.group("de") else f" (tela {m.group('n')})"
    texto = re.sub(r"\s+", " ", base).strip()
    palavras = []
    for p in texto.split(" "):
        chave = _sem_acento(p.lower())
        # sigla curta em maiúsculas (X, AVP, ICMS) fica como está, se não houver regra para ela
        padrao = p if (p.isupper() and len(re.sub(r"\W", "", p)) <= 4) else p.lower()
        palavras.append(PALAVRAS.get(p.lower(), PALAVRAS.get(chave, padrao)) if p else p)
    texto = " ".join(palavras).strip()
    for padrao, troca in EXPRESSOES:
        texto = re.sub(padrao, troca, texto, flags=re.I)
    texto = texto[:1].upper() + texto[1:]
    texto = re.sub(r"\s+", " ", texto).strip()
    texto = re.sub(r"\s+(?:do|da|de|dos|das)$", "", texto)  # "regras de apuração do" sem o tributo
    return FINAIS.get(texto, texto) + tela


def categoria_revisada(pasta: str) -> str:
    return nome_revisado(pasta).replace(" (tela", " (").strip()



def slug(t: str) -> str:
    t = _sem_acento(t.lower())
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")
