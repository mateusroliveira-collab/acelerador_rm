"""
Biblioteca de fórmulas do RM (arquivos "Fórmulas TOTVS", *.TotvsFormula).

Enviar: um arquivo por chamada (a Vercel limita o corpo a ~4,5 MB; a tela manda vários em
sequência). Cada fórmula do arquivo vira uma linha, classificada por código, título e sistema.
Baixar: uma ou várias fórmulas num .TotvsFormula só, que o RM importa de uma vez.
"""

from collections import Counter
from datetime import datetime

from fastapi import APIRouter, BackgroundTasks, File, HTTPException, UploadFile
from sqlalchemy.exc import IntegrityError

from .. import formulas_totvs as ft
from ..db import SessionLocal
from ..download import resposta_download
from ..models import FormulaTotvs, ImpExpPreview
from ..pesquisa_xml import normalizar
from ..registro_uso import registrar_uso

router = APIRouter(prefix="/api/formulas", tags=["formulas"])

LIMITE_ARQUIVO = 4_000_000  # compactado; a Vercel recusa corpo acima de ~4,5 MB
LIMITE_LISTA = 500
LIMITE_DOWNLOAD = 1000


def _ativas(db):
    return db.query(FormulaTotvs).filter(FormulaTotvs.excluido.isnot(True))


def _guardar_previews(db, previews: dict[str, str]) -> None:
    """Grava as imagens que ainda não existem (duas pessoas enviando ao mesmo tempo: ok)."""
    for h, img in previews.items():
        if db.query(ImpExpPreview.hash).filter(ImpExpPreview.hash == h).first():
            continue
        try:
            db.add(ImpExpPreview(hash=h, conteudo=img))
            db.commit()
        except IntegrityError:
            db.rollback()  # outra chamada gravou a mesma imagem agora


@router.post("/enviar")
async def enviar(tarefas: BackgroundTasks, arquivo: UploadFile = File(...)):
    """Guarda as fórmulas de um .TotvsFormula. Fórmula idêntica já guardada não duplica."""
    conteudo = await arquivo.read()
    if len(conteudo) > LIMITE_ARQUIVO:
        raise HTTPException(status_code=413, detail="Arquivo grande demais (limite de 4 MB). Exporte em partes.")
    try:
        leitura = ft.ler(conteudo)
    except ft.FormatoInvalido as e:
        raise HTTPException(status_code=400, detail=str(e))

    nome = (arquivo.filename or "sem_nome" + ft.EXTENSAO)[:255]
    adicionadas, repetidas = [], []
    db = SessionLocal()
    try:
        hashes = [f.hash for f in leitura.formulas]
        existentes = {
            h for (h,) in _ativas(db).with_entities(FormulaTotvs.hash).filter(FormulaTotvs.hash.in_(hashes)).all()
        }
        _guardar_previews(db, leitura.previews)
        novos = []
        vistos = set()
        for f in leitura.formulas:
            if f.hash in existentes or f.hash in vistos:
                repetidas.append({"codigo": f.codigo, "titulo": f.titulo, "sistema": f.sistema})
                continue
            vistos.add(f.hash)
            reg = FormulaTotvs(
                codcoligada=f.codcoligada,
                aplicacao=f.aplicacao[:5],
                codigo=f.codigo[:64],
                titulo=f.titulo[:255],
                texto=f.texto,
                dependencias=",".join(f.dependencias) or None,
                item_xml=f.item_xml,
                hash=f.hash,
                arquivo_origem=nome,
            )
            db.add(reg)
            novos.append((reg, f))
        db.commit()
        for reg, f in novos:
            adicionadas.append({"id": reg.id, "codigo": f.codigo, "titulo": f.titulo, "sistema": f.sistema})
    finally:
        db.close()

    tarefas.add_task(
        registrar_uso, "formulas", "enviar",
        {"arquivo": nome, "adicionadas": len(adicionadas), "repetidas": len(repetidas)},
    )
    return {
        "arquivo": nome,
        "adicionadas": adicionadas,
        "repetidas": repetidas,
        "ignorados": leitura.ignorados,
    }


def _casa(tokens: list[str], *campos: str) -> bool:
    alvo = " ".join(normalizar(c) for c in campos if c)
    return all(t in alvo for t in tokens)


@router.get("/listar")
def listar(tarefas: BackgroundTasks, q: str = "", aplicacao: str = "", no_texto: bool = False):
    """
    Fórmulas guardadas (sem o XML), com filtro por sistema e pesquisa por código e título
    (e no texto da fórmula, se no_texto). Todas as palavras precisam casar; sem acento.
    """
    tokens = normalizar(q.strip()[:200]).split()
    db = SessionLocal()
    try:
        colunas = [
            FormulaTotvs.id, FormulaTotvs.codcoligada, FormulaTotvs.aplicacao, FormulaTotvs.codigo,
            FormulaTotvs.titulo, FormulaTotvs.dependencias, FormulaTotvs.arquivo_origem, FormulaTotvs.criado_em,
        ]
        if no_texto:
            colunas.append(FormulaTotvs.texto)
        linhas = _ativas(db).with_entities(*colunas).order_by(FormulaTotvs.aplicacao, FormulaTotvs.codigo, FormulaTotvs.id).all()
    finally:
        db.close()

    sistemas = Counter(l.aplicacao or "" for l in linhas)
    versoes = Counter((l.aplicacao, l.codcoligada, l.codigo) for l in linhas)
    filtradas = [
        l for l in linhas
        if (not aplicacao or (l.aplicacao or "") == aplicacao)
        and (not tokens or _casa(tokens, l.codigo, l.titulo, getattr(l, "texto", "") if no_texto else ""))
    ]
    if len(tokens) and len(q.strip()) >= 3:
        tarefas.add_task(registrar_uso, "formulas", "pesquisar", {"busca": q.strip()[:100], "total": len(filtradas)})
    return {
        "total": len(filtradas),
        "total_geral": len(linhas),
        "sistemas": [
            {"aplicacao": a, "sistema": ft.nome_do_sistema(a), "total": n} for a, n in sorted(sistemas.items())
        ],
        "formulas": [
            {
                "id": l.id,
                "codcoligada": l.codcoligada,
                "aplicacao": l.aplicacao,
                "sistema": ft.nome_do_sistema(l.aplicacao),
                "codigo": l.codigo,
                "titulo": l.titulo,
                "dependencias": [d for d in (l.dependencias or "").split(",") if d],
                "arquivo_origem": l.arquivo_origem,
                "criado_em": l.criado_em.isoformat() if l.criado_em else None,
                "versoes": versoes[(l.aplicacao, l.codcoligada, l.codigo)],
            }
            for l in filtradas[:LIMITE_LISTA]
        ],
    }


@router.get("/baixar")
def baixar(tarefas: BackgroundTasks, ids: str):
    """Um .TotvsFormula com as fórmulas pedidas (ids separados por vírgula), na ordem pedida."""
    try:
        lista = list(dict.fromkeys(int(x) for x in ids.split(",") if x.strip()))
    except ValueError:
        raise HTTPException(status_code=400, detail="ids inválidos (use números separados por vírgula).")
    if not lista:
        raise HTTPException(status_code=400, detail="Escolha ao menos uma fórmula.")
    if len(lista) > LIMITE_DOWNLOAD:
        raise HTTPException(status_code=400, detail=f"No máximo {LIMITE_DOWNLOAD} fórmulas por arquivo.")
    db = SessionLocal()
    try:
        regs = {r.id: r for r in _ativas(db).filter(FormulaTotvs.id.in_(lista)).all()}
        faltando = [i for i in lista if i not in regs]
        if faltando:
            raise HTTPException(status_code=404, detail=f"Fórmula não encontrada: {faltando[0]}.")
        ordenados = [regs[i] for i in lista]
        marcas = set().union(*(ft.marcas_de_preview(r.item_xml or "") for r in ordenados))
        previews = {p.hash: p.conteudo for p in db.query(ImpExpPreview).filter(ImpExpPreview.hash.in_(list(marcas))).all()}
    finally:
        db.close()
    try:
        arquivo = ft.montar_arquivo([r.item_xml for r in ordenados], previews)
    except KeyError:
        raise HTTPException(status_code=500, detail="A imagem de um item não foi encontrada no banco.")
    codigos = [r.codigo for r in ordenados]
    tarefas.add_task(registrar_uso, "formulas", "baixar", {"total": len(codigos), "codigos": codigos[:20]})
    return resposta_download(arquivo, ft.nome_do_arquivo(codigos), "application/octet-stream")


@router.get("/{formula_id}")
def detalhe(formula_id: int):
    """Código, título, sistema, texto e dependências de uma fórmula (sem o XML)."""
    db = SessionLocal()
    try:
        r = _ativas(db).filter(FormulaTotvs.id == formula_id).first()
    finally:
        db.close()
    if not r:
        raise HTTPException(status_code=404, detail="Fórmula não encontrada.")
    return {
        "id": r.id,
        "codcoligada": r.codcoligada,
        "aplicacao": r.aplicacao,
        "sistema": ft.nome_do_sistema(r.aplicacao),
        "codigo": r.codigo,
        "titulo": r.titulo,
        "texto": r.texto or "",
        "dependencias": [d for d in (r.dependencias or "").split(",") if d],
        "arquivo_origem": r.arquivo_origem,
        "criado_em": r.criado_em.isoformat() if r.criado_em else None,
    }


@router.delete("/{formula_id}")
def excluir(formula_id: int, tarefas: BackgroundTasks):
    """Exclusão reversível: marca como excluída (a linha fica no banco)."""
    db = SessionLocal()
    try:
        r = _ativas(db).filter(FormulaTotvs.id == formula_id).first()
        if not r:
            raise HTTPException(status_code=404, detail="Fórmula não encontrada.")
        r.excluido = True
        r.excluido_em = datetime.utcnow()
        codigo = r.codigo
        db.commit()
    finally:
        db.close()
    tarefas.add_task(registrar_uso, "formulas", "excluir", {"id": formula_id, "codigo": codigo})
    return {"id": formula_id, "excluido": True}
