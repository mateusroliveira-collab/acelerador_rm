"""
Biblioteca de parâmetros gerais do RM (XMLs exportados pelos parâmetros de cada sistema),
organizada por módulo e categoria.

Mesma lógica da biblioteca de XMLs: uma base fixa versionada no Git (data/parametros_base/,
ver catalogo.json) mais os arquivos enviados pelos analistas (banco, exclusão reversível).
Nome, descrição, categoria e módulos podem ser cadastrados pelo site (nos itens da base vão
para anotacao_biblioteca). Baixar devolve o arquivo exatamente como foi guardado; vários de
uma vez vão num .zip.
"""

import hashlib
import io
import re
import zipfile
from collections import Counter
from datetime import datetime

from fastapi import APIRouter, BackgroundTasks, File, HTTPException, UploadFile
from pydantic import BaseModel

from .. import anotacoes
from .. import modulos as mod
from .. import parametros_gerais as pg
from ..db import SessionLocal
from ..download import resposta_download
from ..models import ParametroPersonalizado
from ..nomenclatura import nome_revisado
from ..pesquisa_xml import normalizar
from ..registro_uso import registrar_uso

router = APIRouter(prefix="/api/parametros", tags=["parametros"])

BIBLIOTECA = "parametros"
LIMITE_ZIP = 300
CATEGORIA_PADRAO = "Enviados pelos analistas"


def _ativos(db):
    return db.query(ParametroPersonalizado).filter(ParametroPersonalizado.excluido.isnot(True))


def _decodificar(conteudo: bytes) -> str:
    try:
        return conteudo.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise HTTPException(status_code=400, detail="O arquivo não é um texto XML em UTF-8.")


def _modulos_validos(lista) -> list[str]:
    invalidos = [m for m in (lista or []) if not mod.existe(m)]
    if invalidos:
        raise HTTPException(status_code=422, detail=f"Módulo desconhecido: {', '.join(invalidos)}.")
    return mod.ordenar(lista)


def _itens_base() -> list[dict]:
    notas = anotacoes.todas(BIBLIOTECA)
    iguais = Counter(a.arquivo for a in pg.indice_base())
    itens = []
    for a in pg.indice_base():
        n = notas.get(a.chave)
        itens.append({
            "chave": a.chave,
            "nome": (n and n.nome) or a.nome,
            "modulos": list((n and n.modulos) or a.modulos),
            "categoria": (n and n.categoria) or a.categoria,
            "descricao": (n and n.descricao) or a.descricao or "",
            "codigo": a.codigo,
            "sistema": a.sistema,
            "total": a.total,
            "nome_original": a.nome_original,
            "mesmo_conteudo": iguais[a.arquivo] - 1,
            "personalizado": False,
        })
    return itens


def _de_enviado(p) -> dict:
    return {
        "id": p.id,
        "nome": p.nome or nome_revisado(p.nome_arquivo or "parametros.xml"),
        "modulos": mod.ler_lista(p.modulos) or mod.do_parametro(p.codigo),
        "categoria": p.categoria or CATEGORIA_PADRAO,
        "descricao": p.descricao or "",
        "codigo": p.codigo,
        "sistema": pg.nome_do_sistema(p.codigo),
        "total": p.total_parametros,
        "nome_original": p.nome_arquivo,
        "mesmo_conteudo": 0,
        "personalizado": True,
        "criado_em": p.criado_em.isoformat() if p.criado_em else None,
    }


def _itens_enviados() -> list[dict]:
    try:
        db = SessionLocal()
        try:
            colunas = (
                ParametroPersonalizado.id, ParametroPersonalizado.nome_arquivo, ParametroPersonalizado.codigo,
                ParametroPersonalizado.total_parametros, ParametroPersonalizado.criado_em, ParametroPersonalizado.nome,
                ParametroPersonalizado.modulos, ParametroPersonalizado.categoria, ParametroPersonalizado.descricao,
            )
            return [_de_enviado(p) for p in _ativos(db).with_entities(*colunas).order_by(ParametroPersonalizado.criado_em.desc())]
        finally:
            db.close()
    except Exception:
        return []  # sem banco, lista só a base fixa


def _texto_busca(i: dict) -> str:
    return normalizar(" ".join([i["nome"], i["categoria"], i["descricao"], i["codigo"], i["sistema"], i["nome_original"] or ""]))


@router.get("/listar")
def listar(tarefas: BackgroundTasks, q: str = "", modulo: str = "", categoria: str = ""):
    """
    Base fixa + enviados. Filtra por módulo, categoria e texto (todas as palavras, sem acento,
    em nome, categoria, descrição, código e nome original). Devolve também as contagens por
    módulo e por categoria (do módulo escolhido) para os filtros da tela.
    """
    modulo = mod.normalizar(modulo)
    tokens = normalizar(q.strip()[:200]).split()
    todos = _itens_enviados() + _itens_base()
    por_modulo = Counter(m for i in todos for m in i["modulos"])
    do_modulo = [i for i in todos if not modulo or modulo in i["modulos"]]
    categorias = Counter(i["categoria"] for i in do_modulo)
    filtrados = [
        i for i in do_modulo
        if (not categoria or i["categoria"] == categoria) and all(t in _texto_busca(i) for t in tokens)
    ]
    if len(q.strip()) >= 3:
        tarefas.add_task(registrar_uso, "parametros", "pesquisar", {"busca": q.strip()[:100], "modulo": modulo, "total": len(filtrados)})
    return {
        "total": len(filtrados),
        "arquivos": filtrados,
        "modulos": {m: por_modulo.get(m, 0) for m in mod.ORDEM},
        "categorias": dict(sorted(categorias.items(), key=lambda kv: normalizar(kv[0]))),
    }


@router.post("/enviar")
async def enviar(
    tarefas: BackgroundTasks, arquivo: UploadFile = File(...),
    modulo: str = "", categoria: str = "", descricao: str = "",
):
    """
    Guarda um XML de parâmetros (validado). O mesmo arquivo já guardado não duplica.
    Módulo vazio = deduzido do código (02.xx -> financeiro...); categoria vazia = "Enviados".
    """
    conteudo = await arquivo.read(pg.LIMITE_BYTES + 1)
    try:
        resumo = pg.ler(conteudo)
    except pg.FormatoInvalido as e:
        raise HTTPException(status_code=400, detail=str(e))
    modulos = _modulos_validos([modulo] if modulo else []) or mod.do_parametro(resumo.codigo)
    texto = _decodificar(conteudo)
    h = hashlib.sha256(conteudo).hexdigest()
    nome_original = (arquivo.filename or "parametros.xml")[:255]
    db = SessionLocal()
    try:
        existente = _ativos(db).filter(ParametroPersonalizado.hash == h).first()
        if existente:
            return {**_de_enviado(existente), "repetido": True}
        reg = ParametroPersonalizado(
            codigo=resumo.codigo[:20], nome_arquivo=nome_original, conteudo=texto, total_parametros=resumo.total, hash=h,
            nome=nome_revisado(nome_original)[:255], modulos=mod.gravar_lista(modulos),
            categoria=anotacoes.limpar(categoria, anotacoes.LIMITE_CATEGORIA),
            descricao=anotacoes.limpar(descricao, anotacoes.LIMITE_DESCRICAO),
        )
        db.add(reg)
        db.commit()
        saida = _de_enviado(reg)
    finally:
        db.close()
    tarefas.add_task(registrar_uso, "parametros", "enviar", {"arquivo": nome_original, "codigo": resumo.codigo, "modulos": modulos})
    return {**saida, "repetido": False}


class Cadastro(BaseModel):
    chave: str | None = None  # item da base fixa
    id: int | None = None  # item enviado
    nome: str | None = None
    descricao: str | None = None
    categoria: str | None = None
    modulos: list[str] = []


@router.put("/cadastro")
def cadastrar(pedido: Cadastro, tarefas: BackgroundTasks):
    """Nome, descrição, categoria e módulos de um item (vazio = volta ao padrão do arquivo)."""
    modulos = _modulos_validos(pedido.modulos)
    if pedido.id is not None:
        db = SessionLocal()
        try:
            r = _ativos(db).filter(ParametroPersonalizado.id == pedido.id).first()
            if not r:
                raise HTTPException(status_code=404, detail="Arquivo de parâmetros não encontrado.")
            r.nome = anotacoes.limpar(pedido.nome, anotacoes.LIMITE_NOME)
            r.descricao = anotacoes.limpar(pedido.descricao, anotacoes.LIMITE_DESCRICAO)
            r.categoria = anotacoes.limpar(pedido.categoria, anotacoes.LIMITE_CATEGORIA)
            r.modulos = mod.gravar_lista(modulos)
            db.commit()
            item = _de_enviado(r)
        finally:
            db.close()
    else:
        if not pedido.chave or not pg.item_base(pedido.chave):
            raise HTTPException(status_code=404, detail="Item da biblioteca não encontrado.")
        anotacoes.gravar(BIBLIOTECA, pedido.chave, pedido.nome, pedido.descricao, pedido.categoria, modulos)
        item = next(i for i in _itens_base() if i["chave"] == pedido.chave)
    tarefas.add_task(registrar_uso, "parametros", "cadastrar", {"chave": pedido.chave, "id": pedido.id})
    return item


def _carregar(chave: str | None, id: int | None) -> tuple[str, str, bytes]:
    """(nome do download, nome exibido, conteúdo) da base fixa (chave) ou de um enviado (id)."""
    if id is not None:
        db = SessionLocal()
        try:
            r = _ativos(db).filter(ParametroPersonalizado.id == id).first()
        finally:
            db.close()
        if not r:
            raise HTTPException(status_code=404, detail="Arquivo de parâmetros não encontrado.")
        nome = r.nome or nome_revisado(r.nome_arquivo or "parametros.xml")
        return _nome_download(nome), nome, (r.conteudo or "").encode("utf-8")
    if not chave:
        raise HTTPException(status_code=400, detail="Informe a chave do item da base ou o id do arquivo enviado.")
    achado = pg.conteudo_base(chave)
    if not achado:
        raise HTTPException(status_code=404, detail="Arquivo não encontrado.")
    item, conteudo = achado
    nota = anotacoes.todas(BIBLIOTECA).get(chave)
    nome = (nota and nota.nome) or item.nome
    return _nome_download(nome), nome, conteudo


def _nome_download(nome: str) -> str:
    return re.sub(r'[\\/:*?"<>|]+', "-", nome).strip() + ".xml"


@router.get("/baixar")
def baixar(tarefas: BackgroundTasks, chave: str | None = None, id: int | None = None):
    nome_arquivo, _, conteudo = _carregar(chave, id)
    tarefas.add_task(registrar_uso, "parametros", "baixar", {"arquivo": nome_arquivo})
    return resposta_download(conteudo, nome_arquivo, "application/xml")


class PedidoZip(BaseModel):
    chaves: list[str] = []  # da base fixa
    ids: list[int] = []  # enviados


@router.post("/baixar-varios")
def baixar_varios(pedido: PedidoZip, tarefas: BackgroundTasks):
    """Vários arquivos num .zip (nomes repetidos ganham um sufixo)."""
    total = len(pedido.chaves) + len(pedido.ids)
    if not total:
        raise HTTPException(status_code=400, detail="Escolha ao menos um arquivo.")
    if total > LIMITE_ZIP:
        raise HTTPException(status_code=400, detail=f"No máximo {LIMITE_ZIP} arquivos por vez.")
    buffer = io.BytesIO()
    usados: set[str] = set()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as z:
        for nome, _, conteudo in [_carregar(c, None) for c in pedido.chaves] + [_carregar(None, i) for i in pedido.ids]:
            final, n = nome, 2
            while final.lower() in usados:
                base, _, ext = nome.rpartition(".")
                final = f"{base or nome} ({n}).{ext}" if base else f"{nome} ({n})"
                n += 1
            usados.add(final.lower())
            z.writestr(final, conteudo)
    tarefas.add_task(registrar_uso, "parametros", "baixar-varios", {"total": total})
    return resposta_download(buffer.getvalue(), f"parametros_{total}.zip", "application/zip")


@router.get("/resumo")
def resumo(chave: str | None = None, id: int | None = None):
    """Parâmetros do arquivo por página do assistente do RM, com as páginas ligadas ao nome do item."""
    _, nome, conteudo = _carregar(chave, id)
    try:
        r = pg.ler(conteudo)
    except pg.FormatoInvalido as e:
        raise HTTPException(status_code=422, detail=str(e))
    relacionadas = pg.paginas_relacionadas(nome, [p["pagina"] for p in r.paginas])
    return {"arquivo": nome, **r.para_dict(), "relacionadas": relacionadas}


@router.delete("/{parametro_id}")
def excluir(parametro_id: int, tarefas: BackgroundTasks):
    """Exclusão reversível de um arquivo enviado (a base fixa não passa por aqui)."""
    db = SessionLocal()
    try:
        r = _ativos(db).filter(ParametroPersonalizado.id == parametro_id).first()
        if not r:
            raise HTTPException(status_code=404, detail="Arquivo de parâmetros não encontrado.")
        r.excluido = True
        r.excluido_em = datetime.utcnow()
        nome = r.nome_arquivo
        db.commit()
    finally:
        db.close()
    tarefas.add_task(registrar_uso, "parametros", "excluir", {"id": parametro_id, "arquivo": nome})
    return {"id": parametro_id, "excluido": True}
