"""
Biblioteca de parâmetros gerais do RM (XMLs exportados pelos parâmetros de um sistema).

Mesma lógica da biblioteca de XMLs: uma base fixa versionada no Git (data/parametros_base/)
mais os arquivos enviados pelos analistas (banco, exclusão reversível). Baixar devolve o
arquivo exatamente como foi guardado; vários de uma vez vão num .zip.
"""

import hashlib
import io
import zipfile
from datetime import datetime

from fastapi import APIRouter, BackgroundTasks, File, HTTPException, UploadFile
from pydantic import BaseModel

from .. import parametros_gerais as pg
from ..db import SessionLocal
from ..download import resposta_download
from ..models import ParametroPersonalizado
from ..pesquisa_xml import normalizar
from ..registro_uso import registrar_uso

router = APIRouter(prefix="/api/parametros", tags=["parametros"])

LIMITE_ZIP = 200


def _ativos(db):
    return db.query(ParametroPersonalizado).filter(ParametroPersonalizado.excluido.isnot(True))


def _decodificar(conteudo: bytes) -> str:
    try:
        return conteudo.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise HTTPException(status_code=400, detail="O arquivo não é um texto XML em UTF-8.")


@router.get("/listar")
def listar(tarefas: BackgroundTasks, q: str = ""):
    """Arquivos da base fixa + enviados, filtrando pelo nome (todas as palavras, sem acento)."""
    tokens = normalizar(q.strip()[:200]).split()
    itens = [
        {"nome": a.nome, "codigo": a.codigo, "sistema": a.sistema, "total": a.total, "personalizado": False}
        for a in pg.indice_base()
    ]
    try:
        db = SessionLocal()
        try:
            for p in _ativos(db).with_entities(
                ParametroPersonalizado.id, ParametroPersonalizado.nome_arquivo, ParametroPersonalizado.codigo,
                ParametroPersonalizado.total_parametros, ParametroPersonalizado.criado_em,
            ).order_by(ParametroPersonalizado.criado_em.desc()).all():
                itens.append({
                    "id": p.id, "nome": p.nome_arquivo, "codigo": p.codigo, "sistema": pg.nome_do_sistema(p.codigo),
                    "total": p.total_parametros, "personalizado": True,
                    "criado_em": p.criado_em.isoformat() if p.criado_em else None,
                })
        finally:
            db.close()
    except Exception:
        pass  # sem banco, lista só a base fixa
    filtrados = [i for i in itens if all(t in normalizar(i["nome"]) for t in tokens)] if tokens else itens
    if len(q.strip()) >= 3:
        tarefas.add_task(registrar_uso, "parametros", "pesquisar", {"busca": q.strip()[:100], "total": len(filtrados)})
    return {"total": len(filtrados), "arquivos": filtrados}


@router.post("/enviar")
async def enviar(tarefas: BackgroundTasks, arquivo: UploadFile = File(...)):
    """Guarda um XML de parâmetros (validado). O mesmo arquivo já guardado não duplica."""
    conteudo = await arquivo.read()
    try:
        resumo = pg.ler(conteudo)
    except pg.FormatoInvalido as e:
        raise HTTPException(status_code=400, detail=str(e))
    texto = _decodificar(conteudo)
    h = hashlib.sha256(conteudo).hexdigest()
    nome = (arquivo.filename or "parametros.xml")[:255]
    db = SessionLocal()
    try:
        existente = _ativos(db).filter(ParametroPersonalizado.hash == h).first()
        if existente:
            return {"id": existente.id, "nome": existente.nome_arquivo, "codigo": existente.codigo,
                    "total": existente.total_parametros, "repetido": True}
        reg = ParametroPersonalizado(
            codigo=resumo.codigo[:20], nome_arquivo=nome, conteudo=texto, total_parametros=resumo.total, hash=h,
        )
        db.add(reg)
        db.commit()
        novo_id = reg.id
    finally:
        db.close()
    tarefas.add_task(registrar_uso, "parametros", "enviar", {"arquivo": nome, "codigo": resumo.codigo})
    return {"id": novo_id, "nome": nome, "codigo": resumo.codigo, "total": resumo.total, "repetido": False}


def _carregar(arquivo: str | None, id: int | None) -> tuple[str, bytes]:
    """(nome, conteúdo) da base fixa (arquivo) ou de um enviado (id)."""
    if id is not None:
        db = SessionLocal()
        try:
            r = _ativos(db).filter(ParametroPersonalizado.id == id).first()
        finally:
            db.close()
        if not r:
            raise HTTPException(status_code=404, detail="Arquivo de parâmetros não encontrado.")
        return r.nome_arquivo, (r.conteudo or "").encode("utf-8")
    if not arquivo:
        raise HTTPException(status_code=400, detail="Informe o arquivo da base ou o id do arquivo enviado.")
    caminho = pg.caminho_base(arquivo)
    if not caminho:
        raise HTTPException(status_code=404, detail="Arquivo não encontrado.")
    return caminho.name, caminho.read_bytes()


@router.get("/baixar")
def baixar(tarefas: BackgroundTasks, arquivo: str | None = None, id: int | None = None):
    nome, conteudo = _carregar(arquivo, id)
    tarefas.add_task(registrar_uso, "parametros", "baixar", {"arquivo": nome})
    return resposta_download(conteudo, nome, "application/xml")


class PedidoZip(BaseModel):
    arquivos: list[str] = []  # da base fixa
    ids: list[int] = []  # enviados


@router.post("/baixar-varios")
def baixar_varios(pedido: PedidoZip, tarefas: BackgroundTasks):
    """Vários arquivos num .zip (nomes repetidos ganham um sufixo)."""
    total = len(pedido.arquivos) + len(pedido.ids)
    if not total:
        raise HTTPException(status_code=400, detail="Escolha ao menos um arquivo.")
    if total > LIMITE_ZIP:
        raise HTTPException(status_code=400, detail=f"No máximo {LIMITE_ZIP} arquivos por vez.")
    buffer = io.BytesIO()
    usados: set[str] = set()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as z:
        for nome, conteudo in [_carregar(a, None) for a in pedido.arquivos] + [_carregar(None, i) for i in pedido.ids]:
            final, n = nome, 2
            while final.lower() in usados:
                base, _, ext = nome.rpartition(".")
                final = f"{base or nome} ({n}).{ext}" if base else f"{nome} ({n})"
                n += 1
            usados.add(final.lower())
            z.writestr(final, conteudo)
    tarefas.add_task(registrar_uso, "parametros", "baixar-varios", {"total": total})
    return resposta_download(buffer.getvalue(), f"parametros_gerais_{total}.zip", "application/zip")


@router.get("/resumo")
def resumo(arquivo: str | None = None, id: int | None = None):
    """Parâmetros do arquivo por página do assistente do RM (nome, tipo e valor)."""
    nome, conteudo = _carregar(arquivo, id)
    try:
        r = pg.ler(conteudo)
    except pg.FormatoInvalido as e:
        raise HTTPException(status_code=422, detail=str(e))
    return {"arquivo": nome, **r.para_dict()}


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
