"""
Leitura dos XMLs de parâmetros gerais exportados pelo RM.

Formato (exportação dos parâmetros de um sistema, ex.: 04.01 = Gestão de Estoque, Compras e
Faturamento):
  <_x0030_4.01>                                  <- código do parâmetro ("04.01"), escapado pelo .NET
    <MovGeralParamsForm>                         <- página do assistente de parâmetros
      <ClassName>RM.Mov.Parametros.MovGeralParams</ClassName>
      <ClassProps>NumDecPeso</ClassProps>        <- nome do parâmetro
      <Conteudo xsi:type="xs:int">2</Conteudo>   <- valor (vazio/ausente = sem valor)
    </MovGeralParamsForm>
    ...
O arquivo é guardado e baixado exatamente como veio; aqui só se lê para listar e resumir.

Base fixa (versionada no Git): data/parametros_base/catalogo.json lista cada item com módulo,
categoria, nome revisado e o arquivo de conteúdo (arquivos/<código>-<hash>.xml, guardado uma
vez só, porque os analistas exportam o sistema inteiro com o nome da tela que querem mostrar).
Para acrescentar itens use scripts/montar_catalogo_parametros.py.
Lógica pura, sem banco.
"""

from __future__ import annotations

import json
import re
import unicodedata
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from . import modulos as mod
from .config import BASE_DIR

PASTA_BASE = BASE_DIR / "data" / "parametros_base"
CATALOGO = PASTA_BASE / "catalogo.json"
LIMITE_BYTES = 5_000_000

_XSI_TYPE = "{http://www.w3.org/2001/XMLSchema-instance}type"
_ESCAPE_NET = re.compile(r"_x([0-9A-Fa-f]{4})_")

# Código do parâmetro (raiz) -> sistema. Os nomes depois do "—" vêm das pastas em que os
# analistas organizaram as exportações (conferir com o RM). Os demais aparecem pelo código.
SISTEMAS = {
    "01.01": "Gestão Contábil — Plano de contas",
    "01.02": "Gestão Contábil — Lançamentos",
    "01.04": "Gestão Contábil — Fechamento",
    "01.05": "Gestão Contábil — Utilitários",
    "01.06": "Gestão Contábil — Rotinas legais",
    "02.01": "Gestão Financeira — Contas a pagar",
    "02.02": "Gestão Financeira — Contas a receber",
    "02.03": "Gestão Financeira — Controle bancário",
    "02.04": "Gestão Financeira — Controle gerencial",
    "02.05": "Gestão Financeira — Integração contábil",
    "02.06": "Gestão Financeira — Integração imobiliária",
    "02.07": "Gestão Financeira — Inteligência artificial",
    "03.01": "Gestão Fiscal — Identificação de regras de apuração",
    "03.02": "Gestão Fiscal — Apuração de tributos",
    "03.03": "Gestão Fiscal — Escrituração",
    "03.04": "Gestão Fiscal — Rotinas legais",
    "03.05": "Gestão Fiscal — Integração",
    "03.06": "Gestão Fiscal — Parâmetros gerais",
    "04.01": "Gestão de Estoque, Compras e Faturamento — Parâmetros gerais",
    "05.01": "Gestão Patrimonial — Cadastro de bens",
    "05.02": "Gestão Patrimonial — Cálculos",
    "05.03": "Gestão Patrimonial — Ocorrências",
    "05.05": "Gestão Patrimonial — Integração",
}

# Página do assistente (tag sem "ParamsForm") -> nome como aparece no RM / na pasta de exemplos.
PAGINAS = {
    "MovGeral": "Definições gerais",
    "MovGeralNumMov": "Numeração geral",
    "MovGeralNumSeqMov": "Numeração por filial",
    "MovGeralSegNumSequencial": "Segundo número",
    "MovGeralCalend": "Calendário oficial",
    "MovGeralFunc": "Funcionário",
    "MovGeralMen": "Tabelas-Mensagem",
    "MovGeralNatOrcamento": "Natureza orçamentária/financeira",
    "MovGeralRepres": "Representante",
    "MovGeralTransp": "Transportadora",
    "EstGeralClassificacao": "Tabela de classificação",
    "EstGeralDatas": "Datas opcionais",
    "EstGeralFabricante": "Fabricantes",
    "EstGeralFilial": "Filial",
    "EstGeralLocal": "Local de estoque",
    "EstGeralMarca": "Marcas",
    "EstGeralOpcionais": "Campos opcionais",
    "EstGeralPrd": "Definições de produto",
    "EstGeralProduto": "Produto global",
    "EstGeralPrdGrade": "Grade numerada",
    "EstGeralPrdGradePrecos": "Preços",
    "EstGeralPrdGrupoProduto": "Grupo de produtos",
    "EstGeralPrdLote": "Lote",
    "MovGeralOrcamento": "Orçamento (movimentos)",
    # Contábil
    "CtbParBloqueioContabilidade": "Bloqueio da contabilidade",
    "CtbParCentroCusto": "Centro de custo",
    "CtbParHistPadrao": "Histórico padrão",
    "CtbParImpressao": "Impressão",
    "CtbParLancamento": "Lançamentos contábeis",
    "CtbParLote": "Lote contábil",
    "CtbParMoedaConversao": "Conversão de moedas",
    "CtbParMoedaCorrente": "Moeda corrente",
    "CtbParPeriodoContabil": "Período contábil",
    "CtbParPlanoContas": "Plano de contas",
    "CtbParPlanoContasContabil": "Plano de contas contábil",
    "CtbParPlanoContasGerencial": "Plano de contas gerencial",
    "CtbParSpedContabil": "SPED Contábil",
    # Financeiro
    "FinAI": "Inteligência artificial",
    "FinAVP": "Ajuste a valor presente (AVP)",
    "FinAcordo": "Acordo",
    "FinAlfaOpc": "Campos alfanuméricos opcionais",
    "FinAplFin": "Aplicação financeira",
    "FinAprovacaoLancamentoPagar": "Aprovação de lançamentos a pagar",
    "FinBaixa": "Baixa",
    "FinBaixaImposto": "Baixa de impostos",
    "FinBaixaPagar": "Baixa a pagar",
    "FinBaixaReceber": "Baixa a receber",
    "FinBoletoHibrido": "Boleto híbrido",
    "FinCCaixa": "Conta/caixa",
    "FinCFO": "Cliente/fornecedor",
    "FinCFOOpc": "Cliente/fornecedor (campos opcionais)",
    "FinCaixaAutent": "Autenticação do caixa",
    "FinCaixaGeral": "Caixa (gerais)",
    "FinCaixaRelat": "Relatórios do caixa",
    "FinCaixaTEF": "TEF do caixa",
    "FinCalend": "Calendário oficial",
    "FinCancelBaixa": "Cancelamento da baixa",
    "FinCancelInclusao": "Cancelamento da inclusão",
    "FinCartaoCredito": "Cartão de crédito",
    "FinCartaoCreditoConciliacao": "Cartão de crédito — conciliação",
    "FinCartaoCreditoGerais": "Cartão de crédito — gerais",
    "FinCartaoCreditoGlobal": "Cartão de crédito — global",
    "FinCheckout": "Checkout",
    "FinCheque": "Cheque",
    "FinChequeImpressora": "Impressora de cheque",
    "FinChequePagar": "Cheque a pagar",
    "FinChequeReceber": "Cheque a receber",
    "FinCobEletronica": "Cobrança eletrônica",
    "FinContabil": "Contabilização (gerais)",
    "FinContabilExtrato": "Contabilização do extrato",
    "FinContabilLan": "Contabilização do lançamento",
    "FinContabilLanBx": "Contabilização da baixa",
    "FinContabilLanBxCancel": "Estorno da contabilização da baixa",
    "FinContabilLanBxPagar": "Contabilização da baixa a pagar",
    "FinContabilLanBxReceber": "Contabilização da baixa a receber",
    "FinContabilLanInc": "Contabilização da inclusão",
    "FinContabilLanIncCancel": "Estorno da contabilização da inclusão",
    "FinContabilLanIncPagar": "Contabilização da inclusão a pagar",
    "FinContabilLanIncReceber": "Contabilização da inclusão a receber",
    "FinContabilLote": "Lotes contábeis do financeiro",
    "FinControleOrcamentario": "Controle orçamentário",
    "FinDataOpc": "Datas opcionais",
    "FinDescontoAntecipacao": "Desconto por antecipação",
    "FinExtrato": "Extrato de caixa",
    "FinFatura": "Fatura",
    "FinGerais": "Opções gerais",
    "FinGestaoCaixa": "Gestão de caixa",
    "FinINSS": "Geração de INSS",
    "FinIRRF": "Geração de IRRF",
    "FinIRRFPF": "Geração de IRRF PF",
    "FinIRRFPJ": "Geração de IRRF PJ",
    "FinIRRFPJRec": "Geração de IRRF PJ (a receber)",
    "FinIntBancaria": "Integração bancária",
    "FinIntLabore": "Integração Labore",
    "FinIntegracaoImb": "Integração imobiliária",
    "FinLanAlteracao": "Alteração de lançamentos",
    "FinLanCliFor": "Situação do cliente/fornecedor",
    "FinLanCliente": "Situação dos clientes",
    "FinLanInclusao": "Inclusão de lançamentos",
    "FinLanInclusaoPagar": "Inclusão a pagar",
    "FinLanInclusaoReceber": "Inclusão a receber",
    "FinLanIntegracaoFiscal": "Integração fiscal",
    "FinLancamento": "Lançamentos (gerais)",
    "FinOrcamento": "Definição de orçamento",
    "FinPagEletronico": "Pagamento eletrônico",
    "FinPagamentoRecorrente": "Recorrência",
    "FinPaymentHub": "Payment Hub",
    "FinRetBancario": "Retorno bancário",
    "FinTabOpc": "Tabelas opcionais",
    "FinTributoPagar": "Geração de retenções",
    "FinValorLiquido": "Valor líquido",
    "FinValorOpc": "Valores opcionais",
    # Fiscal
    "FisApurTrbFed": "Apuração de tributos federais",
    "FisClassifFedMun": "Classificação federal por município",
    "FisClassifIBGEMun": "Classificação IBGE do município",
    "FisCompensacaoTrbFed": "Compensação de tributos federais",
    "FisDAPIMG": "Rotinas DAPI (MG)",
    "FisDefaultLaf": "Valores padrão do lançamento fiscal",
    "FisDirTemp": "Diretório de arquivos temporários",
    "FisGeraGuias": "Guias de recolhimento",
    "FisGeraGuiasDARF": "Guias de recolhimento — DARF",
    "FisGeraGuiasDARFContribuicoes": "Guias de recolhimento — DARF de contribuições",
    "FisGeraGuiasDARFIRRF": "Guias de recolhimento — DARF de IRRF",
    "FisGeraGuiasGPS": "Guias de recolhimento — GPS",
    "FisICMSIPILaf": "Lançamento fiscal — ICMS e IPI",
    "FisICMSLaf": "Lançamento fiscal — ICMS",
    "FisIPILaf": "Lançamento fiscal — IPI",
    "FisImpLaf": "Lançamento fiscal — impostos",
    "FisIntegCont": "Integração contábil",
    "FisIntegFat": "Integração com o faturamento",
    "FisIntegFin": "Integração financeira",
    "FisIntegTAF": "Integração com o TAF",
    "FisLDC": "LDC",
    "FisLafGerais": "Lançamento fiscal — dados gerais",
    "FisLafSaida": "Operações de saída",
    "FisMatrizEstab": "Filial matriz",
    "FisNatOp": "Natureza de operação",
    "FisOPFLX": "Operações (FLX)",
    "FisOPLaf": "Campos opcionais do lançamento fiscal",
    "FisOPLafAlfa": "Campos opcionais — alfanuméricos",
    "FisOPLafData": "Campos opcionais — datas",
    "FisOPLafValor": "Campos opcionais — valores",
    "FisParGeral": "Parâmetros gerais do fiscal",
    "FisRateio": "Rateios",
    "FisRegApurICMS": "Regras de apuração do ICMS",
    "FisRegApurICMSCFO": "Regras de apuração do ICMS por cliente/fornecedor",
    "FisRegApurIPI": "Regras de apuração do IPI",
    "FisRegApurIRPJ": "Regras de apuração do IRPJ",
    "FisRegApurTrbFed": "Regras de apuração de tributos federais",
    "FisTabTipoPrd": "Tabela de classificação (tipo de produto)",
    "FisTabTributo": "Tabela de tributos",
    # Patrimônio
    "PatParAvaliacaoLeasing": "Avaliação de leasing",
    "PatParCalculo": "Cálculo de patrimônio",
    "PatParCalculoAutomatico": "Cálculo automático",
    "PatParContabilizacao": "Integração contábil",
    "PatParEspecBaixa": "Baixa de bens (específicos)",
    "PatParEspecTransfFisica": "Transferência de controle (específicos)",
    "PatParGeraisBaixa": "Baixa de bens",
    "PatParGeraisBens": "Inclusão de bens",
    "PatParGeraisTransfFisica": "Transferência de controle de patrimônios",
    "PatParGruposContas": "Grupos de contas",
    "PatParIntegraCompras": "Integração com compras",
    "PatParLocalizacoes": "Localizações",
    "PatParManualBens": "Inclusão manual de bens",
    "PatParOcorrencias": "Ocorrências de bens",
    "PatParResponsaveis": "Responsáveis",
}

_TIPOS = {
    "xs:boolean": "sim/não",
    "xs:int": "número",
    "xs:short": "número",
    "xs:long": "número",
    "xs:decimal": "decimal",
    "xs:double": "decimal",
    "xs:dateTime": "data",
    "xs:string": "texto",
}


class FormatoInvalido(ValueError):
    """Não é um XML de parâmetros do RM (mensagem pronta para a tela)."""


def desescapar_nome(tag: str) -> str:
    """'_x0030_4.01' -> '04.01' (o .NET escapa caractere inválido no início do nome)."""
    return _ESCAPE_NET.sub(lambda m: chr(int(m.group(1), 16)), tag)


def nome_da_pagina(tag: str) -> str:
    chave = tag[: -len("ParamsForm")] if tag.endswith("ParamsForm") else tag
    if chave in PAGINAS:
        return PAGINAS[chave]
    return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", chave) or tag


def nome_do_sistema(codigo: str) -> str:
    return SISTEMAS.get(codigo, f"Parâmetros {codigo}" if codigo else "Parâmetros")


def _valor(conteudo: ET.Element | None) -> tuple[str | None, str]:
    if conteudo is None:
        return None, ""
    tipo = conteudo.get(_XSI_TYPE, "")
    if len(conteudo):  # valor composto: mostra o XML interno resumido
        texto = " ".join(" ".join(el.itertext()).split())
        return (texto or None), _TIPOS.get(tipo, "composto")
    texto = conteudo.text
    if texto is None:
        return None, _TIPOS.get(tipo, "")
    if tipo == "xs:boolean":
        texto = {"true": "Sim", "false": "Não"}.get(texto.strip().lower(), texto)
    elif tipo == "xs:dateTime" and len(texto) >= 10:
        a, m, d = texto[:10].split("-") if texto[4:5] == "-" else ("", "", "")
        texto = f"{d}/{m}/{a}" if a else texto
    return texto, _TIPOS.get(tipo, tipo.replace("xs:", ""))


@dataclass
class Resumo:
    codigo: str
    sistema: str
    total: int
    paginas: list[dict]  # [{"pagina", "parametros": [{"parametro","classe","tipo","valor"}]}]

    def para_dict(self) -> dict:
        return {"codigo": self.codigo, "sistema": self.sistema, "total": self.total, "paginas": self.paginas}


def ler(conteudo: bytes) -> Resumo:
    if not conteudo or not conteudo.strip():
        raise FormatoInvalido("Arquivo vazio.")
    if len(conteudo) > LIMITE_BYTES:
        raise FormatoInvalido("Arquivo grande demais (limite de 5 MB).")
    try:
        raiz = ET.fromstring(conteudo)
    except ET.ParseError as e:
        raise FormatoInvalido(f"Não é um XML válido ({e}).")
    paginas: dict[str, list[dict]] = {}
    total = 0
    for item in raiz:
        prop = item.findtext("ClassProps")
        if prop is None:
            continue
        valor, tipo = _valor(item.find("Conteudo"))
        paginas.setdefault(nome_da_pagina(item.tag), []).append(
            {"parametro": prop.strip(), "classe": (item.findtext("ClassName") or "").strip(), "tipo": tipo, "valor": valor}
        )
        total += 1
    if not total:
        raise FormatoInvalido(
            "Não encontrei parâmetros neste XML. Envie o arquivo exportado pelos parâmetros do RM "
            "(itens com ClassName, ClassProps e Conteudo)."
        )
    codigo = desescapar_nome(raiz.tag)
    return Resumo(
        codigo=codigo,
        sistema=nome_do_sistema(codigo),
        total=total,
        paginas=[{"pagina": p, "parametros": itens} for p, itens in paginas.items()],
    )


def _normalizar(t: str) -> str:
    t = unicodedata.normalize("NFD", (t or "").lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


_VAZIAS = {"tela", "de", "da", "do", "das", "dos", "e", "a", "o", "com", "por", "para", "gerais", "geral"}


def _radicais(texto: str) -> set[str]:
    """Começo das palavras relevantes (5 letras): 'contabilização' e 'contábil' se encontram."""
    return {p[:5] for p in re.findall(r"[a-z0-9]+", _normalizar(texto)) if len(p) >= 3 and p not in _VAZIAS}


def paginas_relacionadas(nome: str, paginas: list[str]) -> list[str]:
    """
    Páginas do arquivo cujo nome lembra o nome do item ("Baixa (tela 2)" -> Baixa, Baixa a pagar,
    Contabilização da baixa...). Cada exportação traz o sistema inteiro; isto só aponta onde olhar.
    """
    alvo = _radicais(re.sub(r"\(tela[^)]*\)", "", nome))
    if not alvo:
        return []
    pontos = []
    for p in paginas:
        comuns = len(alvo & _radicais(p))
        if comuns:
            pontos.append((-comuns / len(alvo), p))
    return [p for _, p in sorted(pontos)]


@dataclass(frozen=True)
class ArquivoBase:
    chave: str
    nome: str
    modulos: tuple[str, ...]
    categoria: str
    codigo: str
    sistema: str
    total: int
    arquivo: str  # caminho do conteúdo dentro de PASTA_BASE
    nome_original: str
    descricao: str

    @property
    def nome_arquivo(self) -> str:
        """Nome do download: o nome revisado, sem caracteres que o Windows recusa."""
        return re.sub(r'[\\/:*?"<>|]+', "-", self.nome).strip() + ".xml"


@lru_cache(maxsize=1)
def indice_base() -> tuple[ArquivoBase, ...]:
    """Itens fixos (versionados no Git, só mudam com deploy): lidos uma vez por processo."""
    if not CATALOGO.exists():
        return ()
    dados = json.loads(CATALOGO.read_text(encoding="utf-8"))
    totais: dict[str, tuple[str, int]] = {}
    itens = []
    for i in dados.get("itens", []):
        arq = i.get("arquivo", "")
        if arq not in totais:
            caminho = _dentro_da_base(arq)
            if not caminho:
                continue
            try:
                r = ler(caminho.read_bytes())
            except FormatoInvalido:
                continue
            totais[arq] = (r.codigo, r.total)
        codigo, total = totais[arq]
        itens.append(ArquivoBase(
            chave=i["chave"], nome=i["nome"], modulos=tuple(mod.ordenar(i.get("modulos")) or mod.do_parametro(codigo)),
            categoria=i.get("categoria") or "Parâmetros gerais", codigo=codigo, sistema=nome_do_sistema(codigo),
            total=total, arquivo=arq, nome_original=i.get("nome_original", ""), descricao=i.get("descricao", ""),
        ))
    ordem = {m: n for n, m in enumerate(mod.ORDEM)}
    itens.sort(key=lambda a: (ordem.get(a.modulos[0] if a.modulos else "", 99), _normalizar(a.categoria), _normalizar(a.nome)))
    return tuple(itens)


def item_base(chave: str) -> ArquivoBase | None:
    for a in indice_base():
        if a.chave == chave:
            return a
    return None


def _dentro_da_base(relativo: str) -> Path | None:
    pasta = PASTA_BASE.resolve()
    caminho = (pasta / relativo).resolve()
    if pasta not in caminho.parents or not caminho.is_file() or caminho.suffix.lower() != ".xml":
        return None
    return caminho


def conteudo_base(chave: str) -> tuple[ArquivoBase, bytes] | None:
    item = item_base(chave)
    if not item:
        return None
    caminho = _dentro_da_base(item.arquivo)
    return (item, caminho.read_bytes()) if caminho else None
