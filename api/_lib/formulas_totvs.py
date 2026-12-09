"""
Leitura e montagem de arquivos de fórmulas do RM no formato "Fórmulas TOTVS" (*.TotvsFormula).

Formato (o mesmo do Exportar/Importar Fórmula do RM, provider GlbImpExpFormulaProvider):
  - arquivo gzip com um XML dentro;
  - raiz <ArrayOfRMSImpExpDataItem>, um <RMSImpExpDataItem> por fórmula;
  - cada item traz <Provider>, <Data> (DataSet com a linha da GFORMULA: CODCOLIGADA,
    APLICACAO, CODIGO, TITULO, TEXTO...), <OriginalKey>, <DependenceItens> (fórmulas
    usadas por esta, como itens aninhados) e um <Crc> do próprio item.

Regra de ouro: o texto de cada item é guardado e devolvido EXATAMENTE como veio (só a
imagem <preview>, igual em todos os itens, é guardada à parte e recolocada igual). Assim o
Crc do item continua válido e o RM importa o arquivo montado aqui. Lógica pura, sem banco.
"""

from __future__ import annotations

import gzip
import hashlib
import io
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field

EXTENSAO = ".TotvsFormula"
PROVIDER_FORMULA = "GlbImpExpFormulaProvider"

_NS_XSD = "http://www.w3.org/2001/XMLSchema"
_NS_XSI = "http://www.w3.org/2001/XMLSchema-instance"
CABECALHO = (
    '<?xml version="1.0"?>\r\n'
    f'<ArrayOfRMSImpExpDataItem xmlns:xsd="{_NS_XSD}" xmlns:xsi="{_NS_XSI}">\r\n  '
)
RODAPE = "\r\n</ArrayOfRMSImpExpDataItem>"

_TOKEN_ITEM = re.compile(r"<(/?)RMSImpExpDataItem>")
_PREVIEW = re.compile(r"<preview>(.*?)</preview>", re.S)
_MARCA_PREVIEW = "{{PREVIEW:%s}}"
_RE_MARCA = re.compile(r"\{\{PREVIEW:([0-9a-f]{40})\}\}")

LIMITE_DESCOMPACTADO = 60_000_000  # ~60 MB de XML (um arquivo com centenas de fórmulas tem ~10 MB)

# Aplicação (GFORMULA.APLICACAO) -> sistema do RM. Só as letras confirmadas em arquivos reais
# ou de uso consagrado; as outras aparecem como "Aplicação X".
SISTEMAS = {
    "T": "Gestão de Estoque, Compras e Faturamento",
    "D": "Gestão Fiscal",
    "F": "Gestão Financeira",
    "C": "Gestão Contábil",
    "I": "Gestão Patrimonial",
    "G": "Globais",
    "P": "Folha de Pagamento",
    "V": "Recursos Humanos",
    "A": "Automação de Ponto",
}


def nome_do_sistema(aplicacao: str | None) -> str:
    a = (aplicacao or "").strip().upper()
    return SISTEMAS.get(a, f"Aplicação {a}" if a else "Aplicação não informada")


class FormatoInvalido(ValueError):
    """O arquivo não é um .TotvsFormula de fórmulas do RM (mensagem pronta para a tela)."""


@dataclass
class Formula:
    codcoligada: int | None
    aplicacao: str
    codigo: str
    titulo: str
    texto: str
    codtipo: str | None
    grupo: str | None
    item_xml: str  # o <RMSImpExpDataItem>...</RMSImpExpDataItem> original, com o preview trocado por marca
    dependencias: list[str] = field(default_factory=list)  # códigos das fórmulas aninhadas

    @property
    def hash(self) -> str:
        """
        Identifica a MESMA fórmula (coligada, sistema, código, título, texto e dependências).
        Não usa o item inteiro: cada exportação do RM grava um FileId e uma data novos, e a
        mesma fórmula exportada duas vezes viraria duas.
        """
        partes = [str(self.codcoligada), self.aplicacao, self.codigo, self.titulo, self.texto, ",".join(self.dependencias)]
        return hashlib.sha256("\x1f".join(partes).encode("utf-8")).hexdigest()

    @property
    def sistema(self) -> str:
        return nome_do_sistema(self.aplicacao)

    def para_dict(self) -> dict:
        return {
            "codcoligada": self.codcoligada,
            "aplicacao": self.aplicacao,
            "sistema": self.sistema,
            "codigo": self.codigo,
            "titulo": self.titulo,
            "texto": self.texto,
            "dependencias": self.dependencias,
        }


@dataclass
class Leitura:
    formulas: list[Formula]
    previews: dict[str, str]  # sha1 -> conteúdo base64 da imagem
    ignorados: int = 0  # itens de outro provider (não são fórmulas)


def _descompactar(conteudo: bytes) -> str:
    if conteudo[:2] == b"\x1f\x8b":
        try:
            with gzip.GzipFile(fileobj=io.BytesIO(conteudo)) as gz:
                dados = gz.read(LIMITE_DESCOMPACTADO + 1)
        except (OSError, EOFError):
            raise FormatoInvalido("O arquivo está corrompido (não foi possível descompactar).")
        if len(dados) > LIMITE_DESCOMPACTADO:
            raise FormatoInvalido("Arquivo grande demais depois de descompactado.")
    else:
        dados = conteudo  # XML já aberto (alguém descompactou): aceita também
    try:
        return dados.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise FormatoInvalido("O arquivo não é um texto XML em UTF-8.")


def itens_de_topo(texto: str) -> list[str]:
    """Os <RMSImpExpDataItem> de primeiro nível, como texto original (dependências ficam dentro)."""
    prof, inicio, itens = 0, 0, []
    for m in _TOKEN_ITEM.finditer(texto):
        if not m.group(1):
            if prof == 0:
                inicio = m.start()
            prof += 1
        elif prof:
            prof -= 1
            if prof == 0:
                itens.append(texto[inicio:m.end()])
    if prof:
        raise FormatoInvalido("O XML do arquivo está incompleto (item sem fechamento).")
    return itens


def _parse_item(item_xml: str) -> ET.Element:
    envelope = f'<r xmlns:xsd="{_NS_XSD}" xmlns:xsi="{_NS_XSI}">{item_xml}</r>'
    try:
        return ET.fromstring(envelope)[0]
    except ET.ParseError as e:
        raise FormatoInvalido(f"Item com XML inválido ({e}).")


def _linha_gformula(item: ET.Element) -> ET.Element | None:
    data = item.find("Data")
    if data is None:
        return None
    for el in data.iter():
        if el.tag == "GFORMULA" or el.tag.endswith("}GFORMULA"):
            return el
    return None


def _int(texto: str | None) -> int | None:
    try:
        return int((texto or "").strip())
    except ValueError:
        return None


def ler(conteudo: bytes) -> Leitura:
    """Lê um .TotvsFormula (gzip ou XML aberto) e devolve as fórmulas de primeiro nível."""
    if not conteudo:
        raise FormatoInvalido("Arquivo vazio.")
    texto = _descompactar(conteudo)
    if "<ArrayOfRMSImpExpDataItem" not in texto[:2000]:
        raise FormatoInvalido(
            "Não é um arquivo de fórmulas do RM. Exporte pelo RM (Fórmulas > Processos > Exportar), "
            "que gera um arquivo .TotvsFormula."
        )
    formulas: list[Formula] = []
    previews: dict[str, str] = {}
    ignorados = 0
    for bruto in itens_de_topo(texto):
        item = _parse_item(bruto)
        if (item.findtext("Provider") or "").strip() != PROVIDER_FORMULA:
            ignorados += 1
            continue
        linha = _linha_gformula(item)
        if linha is None:
            ignorados += 1
            continue

        def troca(m: re.Match) -> str:
            h = hashlib.sha1(m.group(1).encode("utf-8")).hexdigest()
            previews[h] = m.group(1)
            return f"<preview>{_MARCA_PREVIEW % h}</preview>"

        # Só o preview do próprio item (o 1º); os das dependências ficam como estão.
        guardado = _PREVIEW.sub(troca, bruto, count=1)
        deps = item.find("DependenceItens")
        dependencias = []
        if deps is not None:
            for d in deps.iter("RMSImpExpDataItem"):
                ld = _linha_gformula(d)
                if ld is not None and ld.findtext("CODIGO"):
                    dependencias.append(ld.findtext("CODIGO").strip())
        formulas.append(
            Formula(
                codcoligada=_int(linha.findtext("CODCOLIGADA")),
                aplicacao=(linha.findtext("APLICACAO") or "").strip(),
                codigo=(linha.findtext("CODIGO") or "").strip(),
                titulo=(linha.findtext("TITULO") or "").strip(),
                texto=linha.findtext("TEXTO") or "",
                codtipo=(linha.findtext("CODTIPO") or "").strip() or None,
                grupo=(linha.findtext("GRUPO") or "").strip() or None,
                item_xml=guardado,
                dependencias=dependencias,
            )
        )
    if not formulas:
        raise FormatoInvalido("O arquivo não tem nenhuma fórmula (GFORMULA).")
    return Leitura(formulas=formulas, previews=previews, ignorados=ignorados)


def restaurar_item(item_xml: str, previews: dict[str, str]) -> str:
    """Recoloca a imagem original no lugar da marca (o item volta a ser byte a byte o exportado)."""

    def volta(m: re.Match) -> str:
        if m.group(1) not in previews:
            raise KeyError(m.group(1))
        return previews[m.group(1)]

    return _RE_MARCA.sub(volta, item_xml)


def marcas_de_preview(item_xml: str) -> set[str]:
    return set(_RE_MARCA.findall(item_xml))


def montar_arquivo(itens_xml: list[str], previews: dict[str, str]) -> bytes:
    """Um .TotvsFormula (gzip) com os itens na ordem dada -- o RM importa todos de uma vez."""
    corpo = "\r\n  ".join(restaurar_item(i, previews) for i in itens_xml)
    xml = (CABECALHO + corpo + RODAPE).encode("utf-8")
    return gzip.compress(xml, compresslevel=6, mtime=0)


def nome_do_arquivo(codigos: list[str]) -> str:
    """'T0023.TotvsFormula' para uma fórmula; 'formulas_3.TotvsFormula' para várias."""
    if len(codigos) == 1:
        limpo = re.sub(r'[^A-Za-z0-9._ -]', "_", codigos[0]).strip(" .") or "formula"
        return limpo + EXTENSAO
    return f"formulas_{len(codigos)}{EXTENSAO}"
