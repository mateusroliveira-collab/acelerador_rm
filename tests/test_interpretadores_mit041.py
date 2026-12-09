"""
Interpretadores da MIT 041 por módulo (Patrimônio, Fiscal, Financeiro, Contábil).

Os textos abaixo são MITs SINTÉTICAS, no formato do modelo TOTVS (sumário, títulos numerados,
tabelas em texto), com inconsistências plantadas. Nada de cliente real.
"""

import os
import tempfile

for _v in ("DATABASE_URL", "POSTGRES_URL", "POSTGRES_PRISMA_URL", "DATABASE_URL_UNPOOLED", "PGHOST", "VERCEL"):
    os.environ.pop(_v, None)
os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mkdtemp()}/mit041.db"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from api.index import app  # noqa: E402
from api._lib import backoffice as bo  # noqa: E402
from api._lib.backoffice import documento as dm  # noqa: E402

client = TestClient(app)

CABECALHO = """MIT041
Especificação de Processos –
{produto}
MIT041 – ESPECIFICAÇÃO DE PROCESSOS
1. Dados Gerais
Nome do Cliente: {cliente} Código do Cliente:
Nome do Projeto: Nº do Projeto:
N° Contrato: Produto: TOTVS {produto}
"""

PATRIMONIO = CABECALHO.format(produto="Gestão Patrimonial", cliente="") + """Sumário
1. Dados Gerais .......................................... 3
2. TOTVS Gestão Patrimonial ............................... 3
2.1. Parâmetros Gerais .................................... 3
2
MIT041 – ESPECIFICAÇÃO DE PROCESSOS
2. TOTVS Gestão Patrimonial
2.1. Parâmetros Gerais
Está integrado com:
 TOTVS Gestão de Estoque, Compras e Faturamento
 TOTVS Gestão Contábil
Sugerimos a seguinte máscara para o código do Patrimônio: ##.###.####
Sendo
## - Grupo
##.### - Subgrupo
##.###.#### - Patrimônio
Tamanho do Número do Patrimônio: 6 dígitos
2.2. Cadastros Funcionais
2.2.1. Grupos de Patrimônio
Os grupos agrupam os bens, conforme abaixo:
Veículos
Móveis e Utensílios
2.2.2. Cenários & Cálculos
Será utilizado o cenário de cálculo contábil, com moeda Real (R$).
2.3. Operações
2.3.1. Baixas
A baixa pode ser parcial ou total e será contabilizada.
2.3.2. Integração com Compras
As notas de imobilizado entram pelo tipo de movimento de compra de imobilizado.
2.4. Depreciação Mensal
A depreciação é calculada pela taxa do grupo e contabilizada no TOTVS Gestão Contábil.
3. Descrição resumida do Sub-Processo
1 Parâmetros Gerais P S
2 Grupos de Patrimônio P S
3 Baixas E N
4. Aprovação
Aprovador por Assinatura Data
"""

FISCAL = CABECALHO.format(produto="Gestão Fiscal", cliente="Empresa Exemplo") + """Sumário
1. Dados Gerais .......................................... 3
2. TOTVS Gestão Fiscal .................................... 3
3. Apuração de Impostos ................................... Erro! Indicador não definido.
MIT041 – ESPECIFICAÇÃO DE PROCESSOS
2. TOTVS Gestão Fiscal
2.1. Parâmetros Gerais
Está integrado com:
 TOTVS Gestão Financeira
2.2. Cadastros Filiais
Serão cadastradas as seguintes Filiais:
 1 – Matriz
 2 – Filial Sul
2.3. Cadastro de Tributos
PISC PIS Cumulativo Mensal 0,65%
COFINSC COFINS Cumulativo Mensal 3%
IRRFPJ IRRF PJ Mensal Tipo de movimento
2.4. Cadastro de Natureza Fiscal (CFOP)
1.933 AQUISIÇÃO DE SERVIÇO
1.933.01 Aquisição de serviço tributado pelo ISSQN
5.933 PRESTAÇÃO DE SERVIÇO
5.933.01 Prestação de serviço tributado pelo ISSQN
3. Apuração de Impostos
3.1. PIS / COFINS sobre Faturamento
A empresa está no regime cumulativo, sobre a receita xxxxx, com PIS = 1,65% e COFINS = 7,6%.
3.2. ISS sobre Faturamento
O ISS devido é apurado mensalmente.
3.3. IRRF PJ (Serviços Tomados)
O IRRF é retido conforme o código de receita do fornecedor.
4. Obrigações Acessórias
4.1. Obrigações Federais
 DIRF - Declaração do Imposto de Renda Retido na Fonte
 EFD Contribuições
5. Descrição resumida do Sub-Processo
1 Cadastros - Filiais P S
2 Apuração - ISS P S
2 Apuração - IRRF P S
6. Aprovação
"""

FINANCEIRO = CABECALHO.format(produto="Gestão Financeira", cliente="Empresa Exemplo") + """MIT041 – ESPECIFICAÇÃO DE PROCESSOS
2. TOTVS Gestão Financeira
2.1. Parâmetros Gerais
Está integrado com os sistemas:
 TOTVS Gestão Contábil
2.2. Cadastros Funcionais
2.2.1. Banco / Agência / Conta Corrente
Foram previamente cadastrados os seguintes Bancos:
001 BANCO DO BRASIL S.A.
237 BANCO ITAÚ S.A.
2.2.2. Cadastro de Tipo de Documento
01 Boleto Sem Classificação
02 Adiantamento a Fornecedor Adiantamento
2.2.3. Cadastro de Conta / Caixa
O cadastro de conta/caixa será feito pela empresa.
2.2.4. Classificação Financeira
1 RECEBIMENTOS Não
1.01 Prestação de Serviço Sim
2 PAGAMENTOS Sim
2.01 Fornecedores Sim
2.02 Impostos Não
2.2.5. Cadastro de Cliente / Fornecedor
Máscara do Código (numérica) ######
CPF Obrigatório SIM
CNPJ Único NÃO
2.2.6. Cadastro de Natureza Orçamentária / Financeira
Foi parametrizada a seguinte máscara para a tabela: #.##.###
Foram previamente cadastradas as seguintes Classificações Financeiras:
1 RECEITAS A Receber Sintético
1.01 Vendas A Receber Analítico
1.01.001 Venda de serviço A Receber Analítico
1.1 Outras A Receber Analítico
2 DESPESAS A Pagar Sintético
2.01.001 Tarifa A Receber Analítico
2.02 IMPOSTOS A Pagar Sintético
3. Contas a Pagar
3.1. Inclusão
Os lançamentos a pagar vêm do Compras.
3.2. Pagamento Eletrônico
A remessa de pagamento será gerada pelo borderô.
4. Contas a Receber
4.1. Inclusão
Os lançamentos a receber vêm do Faturamento.
5. Controle Bancário
5.1. Extrato de Caixa
O extrato é atualizado pelas baixas.
6. Descrição detalhada do Sub-Processo
1 Baixas P S
2 Baixas P S
7. Aprovação
"""

CONTABIL = CABECALHO.format(produto="Gestão Contábil", cliente="Empresa Exemplo") + """MIT041 – ESPECIFICAÇÃO DE PROCESSOS
2. TOTVS Gestão Contábil
2.1. Parâmetros Gerais
O Período Contábil será de: 01/01/2025 a 31/12/2025.
Está integrado com o sistema:
 TOTVS Gestão Financeira
2.2. Cadastros Funcionais
2.2.1. Plano de Contas Contábil
A máscara que será utilizada é: #.#.##.####
 1 - ATIVO
 2 - PASSIVO
2.2.2. Centro de Custo / Plano de Contas Gerencial
A máscara do Centro de Custo foi parametrizada com a estrutura: #.##
Só será permitida a movimentação no último nível do Centro de Custo (3º Nível).
2.3. Escrituração
2.3.1. Manutenção de Lançamentos Contábeis
A Data do Lançamento deve estar entre 01/02/2025 e 31/12/2025.
2.4. Rotinas Legais - ECD (SPED Contábil)
Através dos relatórios internos do módulo é possível emitir todos os relatórios oficiais: Diário, Balanço, Balancete e Razão.
2.5. Relatórios Contábeis
Através dos relatórios internos do módulo é possível emitir todos os relatórios oficiais: Diário, Balanço, Balancete e Razão.
3. Integrações – Eventos Contábeis
3.1. Contabilização do Módulo Estoque, Compras e Faturamento
1.2.01 - NF de Compra de Material SIM 1201 1201 91201
1.2.02 - NF de Serviço SIM 1202 1202
2.2.01 - NFS-e Faturamento SIM
1.1.01 - Solicitação de Compra NÃO
EVENTO: 1201 - NF de Compra de Material
TIPO: DEBITO
ESTOQUE VALOR DO ITEM
TIPO: CREDITO
FORNECEDOR VALOR LIQUIDO
EVENTO: 1202 - NF de Serviço
TIPO: DEBITO
DESPESA VALOR DO ITEM
4. Aprovação
"""


def _pontos(r: dict, nivel: str | None = None) -> list[str]:
    return [p["titulo"] for p in r["pontos"] if nivel is None or p["nivel"] == nivel]


def _dado(r: dict, titulo: str) -> dict:
    return next(d for d in r["dados"] if d["titulo"] == titulo)


def _campo(r: dict, bloco: str, rotulo: str) -> str | None:
    return next((c["valor"] for c in _dado(r, bloco)["campos"] if c["rotulo"] == rotulo), None)


# --- Leitura do documento -------------------------------------------------------------------------


def test_documento_separa_secoes_sem_confundir_linhas_de_tabela():
    d = bo.de_texto(FISCAL)
    numeros = [t.numero for t in d.titulos]
    assert numeros[:4] == ["1", "2", "2.1", "2.2"]
    # "1.933 AQUISIÇÃO...", "1 – Matriz", "PISC PIS..." não são títulos
    assert "1.933" not in numeros and all(not t.titulo.isupper() for t in d.titulos)
    assert d.secao(("tributo",)).texto.startswith("PISC")
    assert "MIT041 – ESPECIFICAÇÃO" not in d.texto  # cabeçalho de página removido
    assert [s.numero for s in d.sumario] == ["1", "2", "3"]


def test_titulo_de_tabela_com_numero_de_tipo_de_movimento_nao_vira_secao():
    d = bo.de_texto(CONTABIL)
    assert "1.2.01" not in [t.numero for t in d.titulos]
    assert d.secao(("estoque",)).numero == "3.1"


@pytest.mark.parametrize("conteudo, trecho", [(b"nao e pdf", "não é um PDF"), (b"%PDF-1.4 quebrado", "Não consegui ler")])
def test_pdf_invalido(conteudo, trecho):
    with pytest.raises(dm.DocumentoInvalido, match=trecho):
        bo.ler_pdf(conteudo)


def test_texto_vazio():
    with pytest.raises(dm.DocumentoInvalido):
        bo.de_texto("   ")


# --- Patrimônio ------------------------------------------------------------------------------------


def test_patrimonio_confere_mascara_lote_e_calculo():
    r = bo.INTERPRETADORES["patrimonio"].interpretar(bo.de_texto(PATRIMONIO))
    assert r["modulo"] == "patrimonio"
    assert _campo(r, "Parâmetros gerais", "Máscara do patrimônio") == "##.###.####"
    assert _campo(r, "Parâmetros gerais", "Níveis da máscara") == "2 · 3 · 4 dígitos"
    erros = _pontos(r, "erro")
    assert "Máscara e tamanho do número do patrimônio não batem" in erros
    atencoes = _pontos(r, "atencao")
    assert "Lote contábil não informado" in atencoes
    assert "Forma de cálculo da depreciação não informada" in atencoes
    assert "Taxas de depreciação dos grupos não citadas" not in atencoes  # "taxa do grupo" está na depreciação
    assert "Dados gerais sem o nome do cliente" in atencoes
    assert _dado(r, "Grupos de patrimônio citados")["itens"] == ["Veículos", "Móveis e Utensílios"]
    assert [(e["item"], e["opcao"], e["escopo"]) for e in r["escopo"]] == [("1", "P", "S"), ("2", "P", "S"), ("3", "E", "N")]
    assert "Processos específicos (E) no escopo" in _pontos(r, "info")
    secoes = {s["chave"]: s for s in r["secoes"]}
    assert secoes["baixas"]["encontrada"] and secoes["baixas"]["parametros"]  # liga com a biblioteca de parâmetros
    assert not secoes["acrescimos"]["encontrada"] and not secoes["acrescimos"]["obrigatoria"]


def test_patrimonio_consistente_nao_tem_erro():
    texto = PATRIMONIO.replace("Tamanho do Número do Patrimônio: 6 dígitos", "Tamanho do Número do Patrimônio: 9 dígitos").replace(
        "Será utilizado o cenário", "Lote Contábil com Código=55. Cota proporcional. Será utilizado o cenário"
    )
    r = bo.INTERPRETADORES["patrimonio"].interpretar(bo.de_texto(texto))
    assert _pontos(r, "erro") == []
    assert _campo(r, "Parâmetros gerais", "Lote contábil (depreciação e ocorrências)") == "55"
    assert _campo(r, "Parâmetros gerais", "Forma de cálculo") == "Cota proporcional"


# --- Fiscal ------------------------------------------------------------------------------------------


def test_fiscal_confere_regime_obrigacoes_e_modelo():
    r = bo.INTERPRETADORES["fiscal"].interpretar(bo.de_texto(FISCAL))
    assert _campo(r, "Parâmetros gerais", "Estabelecimentos") == "1 – Matriz; 2 – Filial Sul"
    assert _campo(r, "Parâmetros gerais", "Regime de PIS/COFINS") == "Cumulativo"
    assert [t[0] for t in _dado(r, "Tributos cadastrados")["linhas"]] == ["PISC", "COFINSC", "IRRFPJ"]
    assert _campo(r, "Naturezas fiscais (CFOP)", "Naturezas analíticas listadas") == "2"
    erros = _pontos(r, "erro")
    assert "Regime cumulativo com alíquotas do não cumulativo" in erros
    assert "Texto de modelo não preenchido (xxx)" in erros
    atencoes = _pontos(r, "atencao")
    assert "Retenções sem a EFD-Reinf nas obrigações" in atencoes
    assert "A MIT cita a DIRF" in atencoes
    assert "Tributo apurado sem cadastro na tabela de tributos" in atencoes  # ISS
    assert "Número de item repetido na tabela de escopo" in atencoes
    assert any("Erro! Indicador" in t for t in atencoes)
    assert "Dados gerais sem o nome do cliente" not in atencoes


# --- Financeiro ----------------------------------------------------------------------------------------


def test_financeiro_confere_hierarquias_e_bancos():
    r = bo.INTERPRETADORES["financeiro"].interpretar(bo.de_texto(FINANCEIRO))
    pontos = {p["titulo"]: p for p in r["pontos"]}
    assert "2 PAGAMENTOS" in pontos["Classificação sintética aceitando lançamento"]["detalhe"]
    assert "2.02 Impostos" in pontos["Classificação do último nível sem permitir lançamento"]["detalhe"]
    assert "237 BANCO ITAÚ" in " ".join(pontos)  # 237 é Bradesco
    assert "1.1" in pontos["Natureza com código fora da máscara"]["detalhe"]
    assert "1.01 Vendas" in pontos["Natureza analítica com itens abaixo"]["detalhe"]
    assert "2.02 IMPOSTOS" in pontos["Natureza sintética sem itens abaixo"]["detalhe"]
    assert "2.01.001 (A Receber) abaixo de 2" in pontos["Natureza do item diferente da do grupo"]["detalhe"]
    assert "A seção de natureza orçamentária fala em \"classificação financeira\"" in pontos
    assert "Integração bancária sem o layout CNAB" in pontos
    assert "CNPJ Único: NÃO" in pontos
    assert "Mesmo processo repetido no escopo" in pontos
    assert _campo(r, "Natureza orçamentária/financeira", "Máscara") == "#.##.###"
    assert ["Máscara do código", "######"] in _dado(r, "Parâmetros do cliente/fornecedor")["linhas"]


# --- Contábil ---------------------------------------------------------------------------------------------


def test_contabil_confere_periodo_mascaras_e_eventos():
    r = bo.INTERPRETADORES["contabil"].interpretar(bo.de_texto(CONTABIL))
    pontos = {p["titulo"]: p for p in r["pontos"]}
    assert "Períodos contábeis diferentes no documento" in pontos
    assert "3º nível" in pontos["Máscara do centro de custo com menos níveis do que o texto cita"]["detalhe"]
    assert "2.2.01" in pontos["Tipo de movimento contábil sem evento"]["detalhe"]
    assert "1.2.02" in pontos["Tipo de movimento contábil sem lote de inclusão ou de estorno"]["detalhe"]
    assert "1202 - NF de Serviço" in pontos["Evento sem partida de débito ou de crédito"]["detalhe"]
    assert any(t.startswith("Seção copiada") for t in pontos)
    assert _campo(r, "Plano de contas", "Grupos principais") == "1 - ATIVO; 2 - PASSIVO"
    tipos = _dado(r, "Tipos de movimento e eventos contábeis")["linhas"]
    assert tipos[0] == ["1.2.01 - NF de Compra de Material", "SIM", "1201", "1201", "91201"]


def test_mit_de_outro_modulo_e_avisada():
    r = bo.INTERPRETADORES["contabil"].interpretar(bo.de_texto(FISCAL))
    assert "Esta MIT parece ser de outro módulo: TOTVS Gestão Fiscal" in _pontos(r, "erro")


# --- API -------------------------------------------------------------------------------------------------


def _pdf(linhas: list[str]) -> bytes:
    """PDF mínimo de uma página com as linhas (Helvetica, WinAnsi), sem biblioteca."""
    def esc(t: str) -> str:
        return t.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    corpo = "BT /F1 10 Tf 40 800 Td 12 TL " + " ".join(f"({esc(l)}) '" for l in linhas) + " ET"
    stream = corpo.encode("cp1252")
    objs = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
    ]
    saida, offsets = b"%PDF-1.4\n", []
    for i, o in enumerate(objs, 1):
        offsets.append(len(saida))
        saida += b"%d 0 obj\n" % i + o + b"\nendobj\n"
    xref = len(saida)
    saida += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1)
    saida += b"".join(b"%010d 00000 n \n" % o for o in offsets)
    saida += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, xref)
    return saida


def test_api_interpreta_pdf_e_texto():
    linhas = [l for l in PATRIMONIO.split("\n") if l.strip()]
    r = client.post("/api/backoffice/patrimonio/interpretar-pdf", files={"arquivo": ("mit.pdf", _pdf(linhas), "application/pdf")})
    assert r.status_code == 200, r.text
    corpo = r.json()
    assert corpo["documento"]["paginas"] == 1
    assert "Máscara e tamanho do número do patrimônio não batem" in _pontos(corpo, "erro")

    t = client.post("/api/backoffice/fiscal/interpretar", json={"texto": FISCAL})
    assert t.status_code == 200 and t.json()["resumo"]["erros"] >= 2


def test_api_referencia_e_erros():
    ref = client.get("/api/backoffice/contabil/referencia").json()
    assert ref["produto"] == "TOTVS Gestão Contábil" and any(s["chave"] == "eventos" for s in ref["secoes"])
    assert client.get("/api/backoffice/compras/referencia").status_code == 404
    assert client.post("/api/backoffice/fiscal/interpretar", json={"texto": " "}).status_code == 400
    r = client.post("/api/backoffice/fiscal/interpretar-pdf", files={"arquivo": ("x.pdf", b"texto", "application/pdf")})
    assert r.status_code == 400 and "PDF" in r.json()["detail"]
