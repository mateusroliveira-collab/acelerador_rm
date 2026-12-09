"""
Peças comuns aos interpretadores de MIT 041 por módulo: o formato do resultado, as conferências
que valem para qualquer MIT (produto, dados gerais, sumário x corpo, texto de modelo esquecido,
seção copiada, tabela de escopo) e utilitários de texto (máscaras, períodos, sistemas integrados).

As regras de cada módulo NÃO ficam aqui: cada interpretador tem as suas seções esperadas, o que
extrair, o que conferir e como apresentar.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field

from .. import parametros_gerais as pg
from .documento import Documento, Secao, norm

NIVEIS = ("erro", "atencao", "info")

PRODUTOS = {
    "patrimonio": ("patrimonial",),
    "fiscal": ("gestao fiscal",),
    "financeiro": ("financeira",),
    "contabil": ("contabil",),
    "materiais": ("estoque", "compras", "faturamento"),
}
NOME_DO_PRODUTO = {
    "patrimonio": "TOTVS Gestão Patrimonial",
    "fiscal": "TOTVS Gestão Fiscal",
    "financeiro": "TOTVS Gestão Financeira",
    "contabil": "TOTVS Gestão Contábil",
    "materiais": "TOTVS Gestão de Estoque, Compras e Faturamento",
}


@dataclass
class Ponto:
    nivel: str  # erro | atencao | info
    titulo: str
    detalhe: str = ""
    secao: str | None = None

    def para_dict(self) -> dict:
        return {"nivel": self.nivel, "titulo": self.titulo, "detalhe": self.detalhe, "secao": self.secao}


@dataclass(frozen=True)
class SecaoEsperada:
    chave: str
    titulo: str
    alternativas: tuple[tuple[str, ...], ...]  # palavras (sem acento) que o título precisa ter
    obrigatoria: bool = True
    parametros: str = ""  # pesquisa na biblioteca de parâmetros do módulo
    explicacao: str = ""  # o que a seção precisa trazer (aparece quando falta)


@dataclass
class Resultado:
    modulo: str
    produto: str
    secoes: list[dict] = field(default_factory=list)
    dados: list[dict] = field(default_factory=list)
    escopo: list[dict] = field(default_factory=list)
    pontos: list[Ponto] = field(default_factory=list)
    documento: dict = field(default_factory=dict)

    def ponto(self, nivel: str, titulo: str, detalhe: str = "", secao: str | None = None) -> None:
        self.pontos.append(Ponto(nivel, titulo, detalhe, secao))

    def campos(self, titulo: str, campos: list[tuple[str, str | None]], nota: str = "") -> None:
        preenchidos = [{"rotulo": r, "valor": v} for r, v in campos if v]
        if preenchidos:
            self.dados.append({"titulo": titulo, "tipo": "campos", "campos": preenchidos, "nota": nota})

    def tabela(self, titulo: str, colunas: list[str], linhas: list[list], nota: str = "") -> None:
        if linhas:
            self.dados.append({"titulo": titulo, "tipo": "tabela", "colunas": colunas, "linhas": linhas, "nota": nota})

    def lista(self, titulo: str, itens: list[str], nota: str = "") -> None:
        if itens:
            self.dados.append({"titulo": titulo, "tipo": "lista", "itens": itens, "nota": nota})

    def para_dict(self) -> dict:
        ordem = {n: i for i, n in enumerate(NIVEIS)}
        pontos = sorted(self.pontos, key=lambda p: ordem.get(p.nivel, 9))
        contagem = Counter(p.nivel for p in pontos)
        return {
            "modulo": self.modulo,
            "produto": self.produto,
            "documento": self.documento,
            "resumo": {
                "secoes_encontradas": sum(1 for s in self.secoes if s["encontrada"]),
                "secoes_esperadas": len(self.secoes),
                "obrigatorias_ausentes": sum(1 for s in self.secoes if s["obrigatoria"] and not s["encontrada"]),
                "erros": contagem.get("erro", 0),
                "atencoes": contagem.get("atencao", 0),
                "infos": contagem.get("info", 0),
                "itens_de_escopo": len(self.escopo),
            },
            "secoes": self.secoes,
            "dados": self.dados,
            "escopo": self.escopo,
            "pontos": [p.para_dict() for p in pontos],
        }


# --- Seções esperadas ------------------------------------------------------------------------


def parametros_relacionados(modulo: str, consulta: str, limite: int = 4) -> list[dict]:
    """Arquivos da biblioteca de parâmetros do módulo cujo nome/categoria tem as palavras."""
    tokens = norm(consulta).split()
    if not tokens:
        return []
    achados = []
    for a in pg.indice_base():
        if modulo not in a.modulos:
            continue
        alvo = norm(f"{a.nome} {a.categoria}")
        if all(t in alvo for t in tokens):
            achados.append({"chave": a.chave, "nome": a.nome, "categoria": a.categoria})
    return achados[:limite]


def conferir_secoes(doc: Documento, r: Resultado, esperadas: list[SecaoEsperada]) -> dict[str, Secao | None]:
    """Marca cada seção esperada como encontrada (ou não) e devolve as seções achadas por chave."""
    achadas: dict[str, Secao | None] = {}
    for e in esperadas:
        s = doc.secao(*e.alternativas)
        achadas[e.chave] = s
        r.secoes.append({
            "chave": e.chave,
            "titulo": e.titulo,
            "obrigatoria": e.obrigatoria,
            "encontrada": s is not None,
            "titulo_no_documento": f"{s.numero} {s.titulo}" if s else None,
            "vazia": bool(s) and bool(e.explicacao) and len(norm(doc.secao_com_filhas(s))) < len(norm(s.titulo)) + 15,
            "explicacao": e.explicacao,
            "parametros": parametros_relacionados(r.modulo, e.parametros) if e.parametros else [],
        })
        if s is None and e.obrigatoria:
            r.ponto("atencao", f"Seção não encontrada: {e.titulo}", e.explicacao or "Confira se o assunto está em outra seção ou se faltou.")
    for x in r.secoes:
        if x["encontrada"] and x["vazia"]:
            r.ponto("atencao", f"Seção sem conteúdo: {x['titulo_no_documento']}", "O título está lá, mas não há texto explicando o processo.", x["titulo_no_documento"])
    return achadas


# --- Conferências comuns -----------------------------------------------------------------------


_PRODUTO = re.compile(r"Produto:\s*(TOTVS[^\n]*?)(?:\s{2,}|\s+Data:|$)", re.M)


def produto_declarado(doc: Documento) -> str | None:
    m = _PRODUTO.search(doc.texto)
    if m:
        return m.group(1).strip()
    m = re.search(r"Especifica[çc][ãa]o de Processos\s*[–-]?\s*\n?\s*(Gest[ãa]o [^\n]+)", doc.texto[:600], re.I)
    return m.group(1).strip() if m else None


def modulo_do_produto(produto: str | None) -> str | None:
    p = norm(produto)
    if not p:
        return None
    for modulo, palavras in PRODUTOS.items():
        if any(x in p for x in palavras):
            return modulo
    return None


def conferir_documento(doc: Documento, r: Resultado) -> None:
    """Produto, dados gerais, sumário x corpo, texto de modelo esquecido e seções copiadas."""
    produto = produto_declarado(doc)
    do_produto = modulo_do_produto(produto)
    r.documento = {
        "produto_declarado": produto,
        "paginas": doc.paginas,
        "titulos": len(doc.titulos),
        "tabelas": len(doc.tabelas),
    }
    if do_produto and do_produto != r.modulo:
        r.ponto(
            "erro",
            f"Esta MIT parece ser de outro módulo: {NOME_DO_PRODUTO[do_produto]}",
            "Use o interpretador do módulo certo: cada módulo tem as suas regras. "
            + ("A de materiais vai no Hub MIT 41." if do_produto == "materiais" else ""),
        )
    if not doc.titulos:
        r.ponto("erro", "Não encontrei os títulos numerados da MIT", "O texto não parece uma MIT 041 (títulos como \"2.1. Parâmetros Gerais\").")

    m = re.search(r"Nome do Cliente:\s*(.*?)\s*C[óo]digo do Cliente:", doc.texto)
    if m is not None and not m.group(1).strip():
        r.ponto("atencao", "Dados gerais sem o nome do cliente", "Preencha cliente, projeto, contrato e data no item Dados Gerais.", "Dados Gerais")
    r.documento["dados_gerais_preenchidos"] = bool(m and m.group(1).strip())

    _conferir_sumario(doc, r)
    _conferir_numeracao(doc, r)
    _conferir_texto_de_modelo(doc, r)
    _conferir_secoes_repetidas(doc, r)


def _conferir_sumario(doc: Documento, r: Resultado) -> None:
    if not doc.sumario:
        return
    corpo: dict[str, list[str]] = {}
    for t in doc.titulos:  # o mesmo título pode aparecer mais de uma vez ("Inclusão" no pagar e no receber)
        corpo.setdefault(t.chave, []).append(t.numero)
    divergentes, ausentes = [], []
    for s in doc.sumario:
        numeros = corpo.get(norm(s.titulo))
        if not numeros:
            ausentes.append(f"{s.numero} {s.titulo}")
        elif s.numero not in numeros:
            divergentes.append(f"{s.titulo}: sumário {s.numero}, corpo {', '.join(numeros)}")
    if divergentes:
        r.ponto("atencao", "Numeração do sumário diferente do corpo", "Atualize o sumário. " + "; ".join(divergentes[:6]))
    if ausentes:
        r.ponto("atencao", "Itens do sumário sem seção no corpo", "; ".join(ausentes[:6]))


def _conferir_numeracao(doc: Documento, r: Resultado) -> None:
    numeros = {t.numero for t in doc.titulos}
    orfaos = [f"{t.numero} {t.titulo}" for t in doc.titulos if "." in t.numero and t.numero.rsplit(".", 1)[0] not in numeros]
    if orfaos:
        r.ponto("atencao", "Numeração dos títulos pula", "Títulos sem o item pai: " + "; ".join(orfaos[:5]) + ". Renumere para o sumário e as referências baterem.")


_MODELO = [
    (re.compile(r"Erro! Indicador n[ãa]o definido|Error! Bookmark not defined", re.I), "Referência quebrada no sumário (\"Erro! Indicador não definido\")"),
    (re.compile(r"(?<![A-Za-z])[xX]{3,}(?![A-Za-z])"), "Texto de modelo não preenchido (xxx)"),
    (re.compile(r"\?{3,}"), "Texto de modelo não preenchido (???)"),
    (re.compile(r"\[(?:inserir|preencher|nome do cliente|cliente)[^\]]*\]", re.I), "Texto de modelo não preenchido ([...])"),
]


def _conferir_texto_de_modelo(doc: Documento, r: Resultado) -> None:
    linhas = doc.texto.split("\n")
    for padrao, titulo in _MODELO:
        onde = [l.strip() for l in linhas if padrao.search(l)]
        if onde:
            exemplos = "; ".join(f"\"{l[:90]}\"" for l in onde[:3])
            r.ponto("erro" if "modelo" in titulo else "atencao", titulo, f"{len(onde)} ocorrência(s): {exemplos}")


def _conferir_secoes_repetidas(doc: Documento, r: Resultado) -> None:
    vistos: dict[str, Secao] = {}
    for s in doc.secoes:
        corpo = norm(s.texto)
        if len(corpo) < 120:
            continue
        if corpo in vistos:
            a = vistos[corpo]
            r.ponto(
                "atencao",
                f"Seção copiada: \"{s.numero} {s.titulo}\" repete o texto de \"{a.numero} {a.titulo}\"",
                "Escreva o conteúdo próprio da seção (ou remova se não fizer parte do escopo).",
                f"{s.numero} {s.titulo}",
            )
        else:
            vistos[corpo] = s


# --- Tabela de escopo (Descrição resumida/detalhada do subprocesso) -----------------------------


_LINHA_ESCOPO = re.compile(r"^(?P<item>\d{1,2})?\s*(?P<nome>.*?)\s*\b(?P<opcao>[PE])\s+(?P<escopo>[SN])\s*$")


def ler_escopo(doc: Documento, r: Resultado, secao: Secao | None) -> None:
    """Itens do escopo (P/E, S/N), com os problemas da tabela (sem marcação, item repetido)."""
    itens: list[dict] = []
    for grupo in doc.tabelas_com("item", "nome"):
        for linha in grupo[1:]:
            cel = [c for c in linha if c]
            if not cel or not re.fullmatch(r"\d{1,3}", cel[0]):
                continue
            opcao = next((c for c in cel[1:] if c in ("P", "E")), "")
            escopo = next((c for c in cel[1:] if c in ("S", "N")), "")
            textos = [c for c in cel[1:] if c not in ("P", "E", "S", "N")]
            itens.append({
                "item": cel[0],
                "nome": textos[0] if textos else "",
                "descricao": textos[1] if len(textos) > 1 else "",
                "opcao": opcao,
                "escopo": escopo,
            })
    if not itens and secao is not None:  # texto colado: só as linhas que terminam com P/E S/N
        for l in secao.texto.split("\n"):
            m = _LINHA_ESCOPO.match(l.strip())
            if m and (m.group("item") or m.group("nome")):
                itens.append({"item": m.group("item") or "", "nome": m.group("nome"), "descricao": "", "opcao": m.group("opcao"), "escopo": m.group("escopo")})
    r.escopo = itens
    if secao is None and not itens:
        return
    if not itens:
        r.ponto("atencao", "Tabela de escopo sem itens", "Liste cada processo com a opção (P/E) e se está no escopo (S/N).", f"{secao.numero} {secao.titulo}")
        return
    onde = f"{secao.numero} {secao.titulo}" if secao else None
    sem_marca = [f"{i['item']} {i['nome']}".strip() for i in itens if not i["opcao"] or not i["escopo"]]
    if sem_marca:
        r.ponto("erro", "Itens do escopo sem P/E ou S/N marcado", "; ".join(sem_marca[:8]), onde)
    repetidos = [n for n, q in Counter(i["item"] for i in itens if i["item"]).items() if q > 1]
    if repetidos:
        r.ponto("atencao", "Número de item repetido na tabela de escopo", f"Item(ns) {', '.join(repetidos)} aparece(m) mais de uma vez.", onde)
    numeros = sorted({int(i["item"]) for i in itens if i["item"].isdigit()})
    if numeros:
        faltando = [str(n) for n in range(1, numeros[-1] + 1) if n not in numeros]
        if faltando:
            r.ponto("atencao", "Numeração da tabela de escopo pula", f"Faltam os itens {', '.join(faltando[:10])}: algum processo saiu da tabela?", onde)
    especificos = [f"{i['item']} {i['nome']}".strip() for i in itens if i["opcao"] == "E"]
    if especificos:
        r.ponto("info", "Processos específicos (E) no escopo", "Confirme se há proposta/horas para: " + "; ".join(especificos[:8]), onde)
    fora = [f"{i['item']} {i['nome']}".strip() for i in itens if i["escopo"] == "N"]
    if fora:
        r.ponto("info", "Processos fora do escopo (N)", "; ".join(fora[:8]), onde)


# --- Utilitários de texto ---------------------------------------------------------------------


_MASCARA = re.compile(r"(?<![\w#])([#9](?:[#9]*)(?:[.\-/][#9]+)*)(?![\w#])")


def mascaras_na_linha(linha: str) -> list[str]:
    return [m for m in _MASCARA.findall(linha) if "#" in m and len(m) >= 2]


def mascara_perto(texto: str, *palavras: str) -> str | None:
    """Primeira máscara (##.##) numa linha que fala de máscara (e das palavras), ou na seguinte."""
    linhas = texto.split("\n")
    for i, l in enumerate(linhas):
        n = norm(l)
        if "mascara" in n and all(p in n for p in palavras):
            for alvo in (l, linhas[i + 1] if i + 1 < len(linhas) else ""):
                achadas = mascaras_na_linha(alvo)
                if achadas:
                    return achadas[0]
    return None


def niveis_da_mascara(mascara: str) -> list[int]:
    """'##.##.#####' -> [2, 2, 5] (dígitos de cada nível)."""
    return [len(p) for p in re.split(r"[.\-/]", mascara) if p]


def codigo_cabe_na_mascara(codigo: str, mascara: str) -> bool:
    niveis = niveis_da_mascara(mascara)
    partes = codigo.split(".")
    return len(partes) <= len(niveis) and all(len(p) == n for p, n in zip(partes, niveis))


_PERIODO = re.compile(r"(\d{2}/\d{2}/\d{4})\s*(?:a|at[ée]|e|-|–)\s*(\d{2}/\d{2}/\d{4})")


def periodos(texto: str) -> list[tuple[str, str]]:
    return list(dict.fromkeys(_PERIODO.findall(texto)))


_SISTEMA = re.compile(r"TOTVS\s+(?:de\s+)?Gest[ãa]o\s+(?:de\s+)?(Estoques?,?\s*Compras\s*e\s*Faturamento|Patrimon\w*|Fiscal|Financeira|Cont[áa]bil|de Compras)", re.I)


def sistemas_citados(texto: str) -> list[str]:
    nomes = []
    for m in _SISTEMA.finditer(texto):
        n = norm(m.group(1))
        if "estoque" in n or "compras" in n:
            nomes.append("Estoque, Compras e Faturamento")
        elif n.startswith("patrimon"):
            nomes.append("Patrimonial")
        elif n.startswith("fiscal"):
            nomes.append("Fiscal")
        elif n.startswith("financ"):
            nomes.append("Financeira")
        else:
            nomes.append("Contábil")
    return list(dict.fromkeys(nomes))


def frase_com(texto: str, *palavras: str) -> str | None:
    """Primeira frase (até o ponto) que tem todas as palavras (sem acento)."""
    corrido = re.sub(r"\s*\n\s*", " ", texto)
    for frase in re.split(r"(?<=[.;:])\s+", corrido):
        n = norm(frase)
        if all(p in n for p in palavras):
            return frase.strip()[:300]
    return None


def linha_com(texto: str, *palavras: str) -> str | None:
    """Primeira linha que tem todas as palavras (sem acento)."""
    for l in texto.splitlines():
        if all(p in norm(l) for p in palavras):
            return l.strip()[:300]
    return None


def onde(s: Secao | None) -> str | None:
    return f"{s.numero} {s.titulo}" if s else None
