"""
Monta (ou acrescenta à) base fixa de parâmetros a partir de pastas organizadas por módulo.

Uso:
    python scripts/montar_catalogo_parametros.py <pasta> <modulo> [<pasta> <modulo> ...]
    ex.: python scripts/montar_catalogo_parametros.py "C:/.../Downloads/Financeiro" financeiro

Cada subpasta vira a CATEGORIA e cada arquivo um item do catálogo, com o nome revisado
(acentos, abreviações e erros de digitação corrigidos; "Baixa 1" -> "Baixa (tela 1)").
O conteúdo é guardado uma vez só (data/parametros_base/arquivos/<código>-<hash>.xml):
os analistas costumam exportar o mesmo sistema inteiro com o nome da tela que queriam mostrar.

Rodar de novo com a mesma pasta atualiza os itens que já existem (mesmo módulo e mesmo arquivo
de origem): a chave e a descrição ficam, nome, categoria e conteúdo são refeitos.

Revise o catalogo.json gerado (nome, categoria, descrição) antes de commitar.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from api._lib import modulos as mod  # noqa: E402
from api._lib import parametros_gerais as pg  # noqa: E402
from api._lib.nomenclatura import categoria_revisada, nome_revisado, slug  # noqa: E402

PASTA = pg.PASTA_BASE
CATALOGO = PASTA / "catalogo.json"

def carregar() -> dict:
    if CATALOGO.exists():
        return json.loads(CATALOGO.read_text(encoding="utf-8"))
    return {"versao": 1, "itens": []}


# Parâmetros que guardam usuário, senha ou credencial do ambiente de quem exportou: o valor é
# apagado antes de entrar na base (que vai para o Git). Ex.: GetUserCheckDtFechamento guarda o
# login de quem pode alterar a data de fechamento. Só valores de TEXTO são apagados: opções
# sim/não, números e códigos de uma letra (ex.: LiberaBloqueioCliForPorSenha, RemetenteEmail = U)
# são configuração, não dado pessoal, e ficam como vieram. E-mail em qualquer parâmetro sai.
_CREDENCIAL = re.compile(
    rb"GetUserCheck|User|Usuario|Login|Senha|Password|Secret|Token|ClientID|KeyId|Email", re.IGNORECASE
)
_ITEM = re.compile(rb"(<ClassProps>([^<]*)</ClassProps>\s*<Conteudo\b[^>]*>)([^<]+)(</Conteudo>)")
_CONFIGURACAO = re.compile(rb"(?:true|false|-?\d+(?:[.,]\d+)?|[A-Za-z])", re.IGNORECASE)


def _limpar_item(m: re.Match) -> bytes:
    prop, valor = m.group(2), m.group(3).strip()
    pessoal = b"@" in valor or (_CREDENCIAL.search(prop) and not _CONFIGURACAO.fullmatch(valor))
    return m.group(1) + m.group(4) if pessoal else m.group(0)


def sem_dados_pessoais(conteudo: bytes) -> bytes:
    return _ITEM.sub(_limpar_item, conteudo)


def acrescentar(catalogo: dict, pasta: Path, modulo: str) -> int:
    if not mod.existe(modulo):
        raise SystemExit(f"Módulo desconhecido: {modulo} (use: {', '.join(mod.ORDEM)})")
    (PASTA / "arquivos").mkdir(parents=True, exist_ok=True)
    chaves = {i["chave"] for i in catalogo["itens"]}
    existentes = {(i["chave"].split("/")[0], i["nome_original"]): i for i in catalogo["itens"]}
    novos = 0
    for arq in sorted(pasta.rglob("*.xml"), key=lambda p: str(p).lower()):
        conteudo = sem_dados_pessoais(arq.read_bytes())
        try:
            resumo = pg.ler(conteudo)
        except pg.FormatoInvalido as e:
            print(f"  ignorado {arq.name}: {e}")
            continue
        rel = arq.relative_to(pasta)
        categoria = categoria_revisada(rel.parts[0]) if len(rel.parts) > 1 else "Parâmetros gerais"
        if len(rel.parts) > 2:  # subpasta da categoria vira parte do nome
            sub = categoria_revisada(rel.parts[1])
            nome = f"{sub}: {nome_revisado(arq.name)[:1].lower()}{nome_revisado(arq.name)[1:]}"
        else:
            nome = nome_revisado(arq.name)
        h = hashlib.sha256(conteudo).hexdigest()
        blob = f"arquivos/{resumo.codigo}-{h[:12]}.xml"
        (PASTA / blob).write_bytes(conteudo)
        modulos = mod.do_parametro(resumo.codigo) or [modulo]
        origem = str(rel).replace("\\", "/")
        ja = existentes.get((modulo, origem))
        if ja is not None:  # de novo a mesma pasta: atualiza no lugar
            ja.update(categoria=categoria, nome=nome, codigo=resumo.codigo, arquivo=blob,
                      modulos=modulos if modulo in modulos else [modulo])
            novos += 1
            continue
        chave = f"{modulo}/{slug(categoria)}/{slug(nome)}"
        base, n = chave, 2
        while chave in chaves:
            chave = f"{base}-{n}"
            n += 1
        chaves.add(chave)
        catalogo["itens"].append({
            "chave": chave,
            "modulos": modulos if modulo in modulos else [modulo],
            "categoria": categoria,
            "nome": nome,
            "nome_original": origem,
            "codigo": resumo.codigo,
            "arquivo": blob,
            "descricao": "",
        })
        novos += 1
    return novos


def main(argv: list[str]) -> None:
    if len(argv) < 2 or len(argv) % 2:
        raise SystemExit(__doc__)
    catalogo = carregar()
    for pasta, modulo in zip(argv[::2], argv[1::2]):
        n = acrescentar(catalogo, Path(pasta), modulo)
        print(f"{pasta} ({modulo}): {n} itens")
    usados = {i["arquivo"] for i in catalogo["itens"]}
    for f in (PASTA / "arquivos").glob("*.xml"):
        if f"arquivos/{f.name}" not in usados:
            f.unlink()
    CATALOGO.write_text(json.dumps(catalogo, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"catálogo: {len(catalogo['itens'])} itens, {len(usados)} conteúdos distintos")


if __name__ == "__main__":
    main(sys.argv[1:])
