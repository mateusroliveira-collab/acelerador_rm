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
Lógica pura, sem banco.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from .config import BASE_DIR

PASTA_BASE = BASE_DIR / "data" / "parametros_base"
LIMITE_BYTES = 5_000_000

_XSI_TYPE = "{http://www.w3.org/2001/XMLSchema-instance}type"
_ESCAPE_NET = re.compile(r"_x([0-9A-Fa-f]{4})_")

# Código do parâmetro (raiz) -> sistema. Os demais aparecem pelo código.
SISTEMAS = {
    "04.01": "Gestão de Estoque, Compras e Faturamento — Parâmetros gerais",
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


@dataclass(frozen=True)
class ArquivoBase:
    nome: str
    codigo: str
    sistema: str
    total: int


@lru_cache(maxsize=1)
def indice_base() -> tuple[ArquivoBase, ...]:
    """Arquivos fixos (versionados no Git, só mudam com deploy): lidos uma vez por processo."""
    if not PASTA_BASE.exists():
        return ()
    itens = []
    for f in sorted(PASTA_BASE.iterdir(), key=lambda p: p.name.lower()):
        if not (f.is_file() and f.suffix.lower() == ".xml"):
            continue
        try:
            r = ler(f.read_bytes())
        except FormatoInvalido:
            continue
        itens.append(ArquivoBase(nome=f.name, codigo=r.codigo, sistema=r.sistema, total=r.total))
    return tuple(itens)


def caminho_base(nome: str) -> Path | None:
    """Arquivo da base fixa pelo nome, sem sair da pasta (nome vem da URL)."""
    pasta = PASTA_BASE.resolve()
    caminho = (pasta / nome).resolve()
    if caminho.parent != pasta or not caminho.is_file() or caminho.suffix.lower() != ".xml":
        return None
    return caminho
