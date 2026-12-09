"""
Leitura de uma MIT 041 de BackOffice (PDF ou texto colado): texto limpo, sumário, seções e
tabelas. É só a leitura do documento: o que cada módulo procura e confere fica no
interpretador do módulo (patrimonio.py, fiscal.py, financeiro.py, contabil.py).
"""

from __future__ import annotations

import io
import re
import unicodedata
from dataclasses import dataclass, field

LIMITE_BYTES = 15_000_000
LIMITE_TEXTO = 400_000


class DocumentoInvalido(ValueError):
    """O arquivo não pôde ser lido como MIT (mensagem pronta para a tela)."""


def norm(texto: str | None) -> str:
    """Minúsculas, sem acento e com espaços simples (para comparar e procurar)."""
    t = unicodedata.normalize("NFKD", texto or "")
    t = "".join(c for c in t if not unicodedata.combining(c)).lower()
    return re.sub(r"\s+", " ", t).strip()


# Cabeçalho repetido em toda página ("MIT041 – ESPECIFICAÇÃO DE PROCESSOS") e o número da
# página que o PDF põe logo antes dele.
_CABECALHO = re.compile(r"^(?:\d{1,3}\s*\n)?\s*MIT\s*0?41\s*[–—-]\s*ESPECIFICA[ÇC][ÃA]O DE PROCESSOS\s*$", re.I | re.M)
_MARCADOR = re.compile(r"^[ \t\uf0b7\uf0a7\uf076\uf0d8\u2022\u25cf\u25aa\u2013-]+(?=\S)", re.M)
# Linha do sumário: "3.1. Parâmetros Gerais ........ 4" (ou "Erro! Indicador não definido.")
_SUMARIO = re.compile(
    r"^(?P<num>\d+(?:\.\d+)*)\.?\s*(?:[–—-]\s*)?(?P<titulo>[^\n]+?)\s*\.{4,}\s*(?P<pag>\d+|Erro!.*|Error!.*)?\s*$", re.M
)
# Título numerado: "2.2.1. Grupos de Patrimonio", "2.1 – Gestão Patrimonial", "3. Contas a Pagar"
_TITULO = re.compile(r"^(?P<num>[1-9]\d?(?:\.[1-9]\d?){0,3})(?P<ponto>\.)?\s*(?P<traco>[–—-]\s*)?(?P<titulo>\S.{1,110})$")
_FIM_DE_DADO = re.compile(r"(?:\b(?:sim|nao|não|SIM|NÃO)|\d)\s*$")


@dataclass
class Titulo:
    numero: str
    titulo: str
    linha: int  # índice da linha no texto limpo
    nivel: int

    @property
    def chave(self) -> str:
        return norm(self.titulo)


@dataclass
class Secao:
    numero: str
    titulo: str
    texto: str  # só o corpo da seção, até o próximo título

    @property
    def chave(self) -> str:
        return norm(self.titulo)


@dataclass
class Tabela:
    linhas: list[list[str]]  # células sem quebra de linha; None vira ""

    @property
    def cabecalho(self) -> str:
        return norm(" ".join(self.linhas[0])) if self.linhas else ""

    def compactas(self, inicio: int = 0) -> list[list[str]]:
        """Linhas só com as células preenchidas (o PDF parte colunas em pedaços vazios)."""
        return [[c for c in l if c] for l in self.linhas[inicio:] if any(l)]


@dataclass
class Documento:
    texto: str
    tabelas: list[Tabela] = field(default_factory=list)
    sumario: list[Titulo] = field(default_factory=list)
    titulos: list[Titulo] = field(default_factory=list)
    secoes: list[Secao] = field(default_factory=list)
    paginas: int | None = None

    @property
    def texto_norm(self) -> str:
        return norm(self.texto)

    def secao(self, *alternativas: tuple[str, ...]) -> Secao | None:
        """Primeira seção cujo título tem todas as palavras de uma das alternativas (sem acento)."""
        for s in self.secoes:
            if any(all(p in s.chave for p in alt) for alt in alternativas):
                return s
        return None

    def secao_com_filhas(self, s: Secao | None) -> str:
        """Texto da seção e das suas subseções (2.3 inclui 2.3.1, 2.3.2...)."""
        if s is None:
            return ""
        partes, dentro = [], False
        for x in self.secoes:
            if x is s:
                dentro = True
            elif dentro and not x.numero.startswith(s.numero + "."):
                break
            if dentro:
                partes.append(f"{x.titulo}\n{x.texto}")
        return "\n".join(partes)

    def tabelas_com(self, *palavras: str) -> list[list[list[str]]]:
        """
        Grupos de tabelas cujo cabeçalho tem todas as palavras, juntando as continuações
        (tabelas sem cabeçalho logo depois, com o mesmo número de colunas). Cada grupo é a
        lista de linhas, a primeira sendo o cabeçalho.
        """
        grupos: list[list[list[str]]] = []
        atual: list[list[str]] | None = None
        largura = 0
        for t in self.tabelas:
            if not t.linhas:
                continue
            if all(p in t.cabecalho for p in palavras):
                atual = list(t.linhas)
                largura = len(t.linhas[0])
                grupos.append(atual)
            elif atual is not None and len(t.linhas[0]) == largura and not _parece_cabecalho(t):
                atual.extend(t.linhas)
            else:
                atual = None
        return grupos


def _parece_cabecalho(t: Tabela) -> bool:
    return any(p in t.cabecalho for p in ("codigo", "descricao", "item", "relatorio", "aprovador", "tipo de movimento"))


def _limpar(texto: str) -> str:
    texto = texto.replace("\r\n", "\n").replace("\r", "\n").replace(" ", " ")
    texto = re.sub(r"[\ue000-\uf8ff]", "", texto)  # marcadores de lista do Word (fonte Symbol)
    texto = _CABECALHO.sub("", texto)
    texto = _MARCADOR.sub("", texto)
    texto = re.sub(r"[ \t]+", " ", texto)
    texto = re.sub(r"\n{3,}", "\n\n", texto)
    return texto.strip()


def _ler_sumario(linhas: list[str]) -> tuple[list[Titulo], set[int]]:
    itens, usadas = [], set()
    for i, l in enumerate(linhas):
        m = _SUMARIO.match(l.strip())
        if m:
            titulo = re.sub(r"\s*\.+\s*$", "", m.group("titulo")).strip(" –-")
            itens.append(Titulo(m.group("num"), titulo, i, m.group("num").count(".") + 1))
            usadas.add(i)
    return itens, usadas


def _ordem(numero: str) -> tuple[int, ...]:
    return tuple(int(p) for p in numero.split("."))


def _eh_titulo(m: re.Match, linha: str, conhecidos: set[str], do_sumario: set[str], anterior: str | None) -> bool:
    numero, titulo = m.group("num"), m.group("titulo").strip()
    if not re.match(r"[A-Za-zÀ-ÿ]", titulo):
        return False
    if norm(titulo) in do_sumario:
        return True  # o sumário confirma
    if anterior and _ordem(numero) < _ordem(anterior):
        return False  # "1.1 Outras A Receber" depois do 2.2.6: linha de tabela, não título
    nivel = numero.count(".") + 1
    if nivel == 1 and not m.group("ponto"):
        return False  # "1 LOTE 3", "1 RECEBIMENTOS Não": linhas de tabela
    letras = re.sub(r"[^A-Za-zÀ-ÿ]", "", titulo)
    if letras and letras.isupper() and len(letras) > 3:
        return False  # títulos não vêm em caixa alta; linhas de tabela (CFOP, classificações) vêm
    if _FIM_DE_DADO.search(titulo) and not m.group("ponto"):
        return False
    if len(linha) > 100 or titulo.endswith((".", ",", ";", ":")):
        return False
    pai = numero.rsplit(".", 1)[0] if "." in numero else None
    return pai is None or pai in conhecidos  # "1.2.10 - NF de ..." sem um "1.2" antes é linha de tabela


def montar(texto: str, tabelas: list | None = None, paginas: int | None = None) -> Documento:
    texto = _limpar(texto)[:LIMITE_TEXTO]
    linhas = texto.split("\n")
    sumario, usadas = _ler_sumario(linhas)
    do_sumario = {norm(t.titulo) for t in sumario}

    titulos: list[Titulo] = []
    conhecidos: set[str] = set()
    for i, l in enumerate(linhas):
        if i in usadas:
            continue
        m = _TITULO.match(l.strip())
        if m and _eh_titulo(m, l.strip(), conhecidos, do_sumario, titulos[-1].numero if titulos else None):
            numero = m.group("num")
            titulos.append(Titulo(numero, m.group("titulo").strip(" –-"), i, numero.count(".") + 1))
            conhecidos.add(numero)

    secoes = []
    for k, t in enumerate(titulos):
        fim = titulos[k + 1].linha if k + 1 < len(titulos) else len(linhas)
        secoes.append(Secao(t.numero, t.titulo, "\n".join(linhas[t.linha + 1 : fim]).strip()))

    tabs = []
    for t in tabelas or []:
        linhas_t = [[re.sub(r"\s+", " ", c or "").strip() for c in (l or [])] for l in (t or [])]
        if any(any(c for c in l) for l in linhas_t):
            tabs.append(Tabela(linhas_t))
    return Documento(texto=texto, tabelas=tabs, sumario=sumario, titulos=titulos, secoes=secoes, paginas=paginas)


def de_texto(texto: str) -> Documento:
    if not (texto or "").strip():
        raise DocumentoInvalido("Cole o texto da MIT 041 ou envie o PDF.")
    return montar(texto)


def ler_pdf(conteudo: bytes) -> Documento:
    if len(conteudo) > LIMITE_BYTES:
        raise DocumentoInvalido("PDF grande demais (limite de 15 MB).")
    if not conteudo.startswith(b"%PDF"):
        raise DocumentoInvalido("O arquivo não é um PDF. Envie a MIT 041 em PDF ou cole o texto.")
    import pdfplumber

    try:
        with pdfplumber.open(io.BytesIO(conteudo)) as pdf:
            textos, tabelas = [], []
            for pagina in pdf.pages:
                textos.append(pagina.extract_text() or "")
                tabelas.extend(pagina.extract_tables())
            paginas = len(pdf.pages)
    except Exception:
        raise DocumentoInvalido("Não consegui ler esse PDF. Confirme se o arquivo não está corrompido ou protegido.")
    texto = "\n".join(textos)
    if not texto.strip():
        raise DocumentoInvalido("O PDF não tem texto (parece digitalizado). Exporte a MIT do Word em PDF ou cole o texto.")
    return montar(texto, tabelas, paginas)
