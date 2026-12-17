"""
Bibliotecas de cadastros em JSON (formato do REST DataServer do RM): séries e tipos de documento.

Cada tipo diz o módulo, o DataServer sugerido, o campo chave e de onde sai o código e o nome
de cada registro. O nome do DataServer NÃO foi conferido num RM real: a tela deixa editar e
lembra o que o analista usou.

Higienização antes de guardar (a biblioteca é compartilhada):
- saem os campos de auditoria do RM (RECCREATEDBY, RECMODIFIEDON...), que trazem usuário e data;
- texto com "@" (e-mail) vira null, e o envio tira os null.
"""

import hashlib
import json
from dataclasses import dataclass, field
from typing import Any

CAMPOS_AUDITORIA = frozenset({"RECCREATEDBY", "RECCREATEDON", "RECMODIFIEDBY", "RECMODIFIEDON"})

LIMITE_CLASSIFICACAO = 60
LIMITE_CLASSIFICACOES = 15
SEPARADOR = "|"  # no banco; uma classificação pode ter vírgula


@dataclass(frozen=True)
class TipoCadastro:
    chave: str
    titulo: str
    singular: str
    modulo: str
    tabela: str
    dataserver: str
    campo_chave: str
    campos_codigo: tuple[str, ...]
    campos_nome: tuple[str, ...]
    sugestoes: tuple[str, ...] = field(default_factory=tuple)

    def para_dict(self) -> dict[str, Any]:
        return {
            "chave": self.chave,
            "titulo": self.titulo,
            "singular": self.singular,
            "modulo": self.modulo,
            "tabela": self.tabela,
            "dataserver": self.dataserver,
            "campo_chave": self.campo_chave,
            "sugestoes": list(self.sugestoes),
        }


TIPOS: dict[str, TipoCadastro] = {
    t.chave: t
    for t in (
        TipoCadastro(
            chave="series",
            titulo="Séries",
            singular="série",
            modulo="materiais",
            tabela="TSERIE",
            dataserver="",  # a confirmar no RM: o analista informa e a tela lembra
            campo_chave="",  # vazio = usa o "id" que o GET devolve
            campos_codigo=("SERIE", "CODSERIE"),
            campos_nome=("DESCRICAO", "NOME"),
            sugestoes=(
                "Entrada", "Saída", "NF-e (modelo 55)", "NFC-e (modelo 65)", "NFS-e", "CT-e",
                "Formulário / manual", "Pedido / orçamento", "Controle interno",
            ),
        ),
        TipoCadastro(
            chave="tipos-documento",
            titulo="Tipos de documento",
            singular="tipo de documento",
            modulo="financeiro",
            tabela="FTDO",
            dataserver="FinTDOData",  # a confirmar no RM
            campo_chave="CODCOLIGADA,CODTDO",
            campos_codigo=("CODTDO",),
            campos_nome=("DESCRICAO", "NOME"),
            sugestoes=(
                "A pagar", "A receber", "Boleto", "Duplicata", "Adiantamento", "Imposto / tributo",
                "Cartão", "Cheque", "Folha / RH", "Nota de débito / crédito",
            ),
        ),
    )
}


def tipo_ou_none(chave: str) -> TipoCadastro | None:
    return TIPOS.get((chave or "").strip().lower())


def higienizar(valor: Any) -> tuple[Any, int]:
    """Tira auditoria e e-mails (também nas tabelas filhas). Devolve (registro, campos mexidos)."""
    mexidos = 0

    def limpar(v: Any) -> Any:
        nonlocal mexidos
        if isinstance(v, list):
            return [limpar(x) for x in v]
        if isinstance(v, dict):
            saida = {}
            for k, x in v.items():
                if str(k).upper() in CAMPOS_AUDITORIA:
                    mexidos += 1
                    continue
                saida[k] = limpar(x)
            return saida
        if isinstance(v, str) and "@" in v:
            mexidos += 1
            return None
        return v

    return limpar(valor), mexidos


def hash_registro(registro: dict) -> str:
    texto = json.dumps(registro, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def _primeiro(registro: dict, campos: tuple[str, ...]) -> str:
    for c in campos:
        v = registro.get(c)
        if v is not None and str(v).strip():
            return str(v).strip()
    return ""


def codigo_de(tipo: TipoCadastro, registro: dict) -> str:
    return _primeiro(registro, tipo.campos_codigo) or _primeiro(registro, ("id",))


def nome_de(tipo: TipoCadastro, registro: dict) -> str:
    return _primeiro(registro, tipo.campos_nome)


def coligada_de(registro: dict) -> int | None:
    try:
        return int(registro.get("CODCOLIGADA"))
    except (TypeError, ValueError):
        return None


def limpar_classificacoes(lista) -> list[str]:
    """Sem espaços sobrando, sem repetidas (sem diferenciar maiúsculas), no máximo 15."""
    saida: list[str] = []
    vistas: set[str] = set()
    for c in lista or []:
        t = " ".join(str(c).replace(SEPARADOR, "/").split())[:LIMITE_CLASSIFICACAO]
        if t and t.lower() not in vistas:
            vistas.add(t.lower())
            saida.append(t)
    return saida[:LIMITE_CLASSIFICACOES]


def gravar_classificacoes(lista) -> str | None:
    return SEPARADOR.join(limpar_classificacoes(lista)) or None


def ler_classificacoes(texto: str | None) -> list[str]:
    return [c for c in (texto or "").split(SEPARADOR) if c]
