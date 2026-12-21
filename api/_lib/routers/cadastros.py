"""
Bibliotecas de cadastros em JSON (séries, tipos de documento, tributos, locais de estoque, grupos
de patrimônio): o analista sobe o JSON do GET do RM (ou guarda direto a resposta do GET feito na
tela), classifica cada registro e depois leva vários para o envio em massa (POST, um por chamada,
pela tela "Postman facilitado").

Enviar: a tela lê os arquivos/textos e manda os registros em partes (a Vercel limita o corpo a
~4,5 MB). Registro idêntico (depois da higienização) já guardado não duplica.
"""

import json
from collections import Counter
from datetime import datetime

from fastapi import APIRouter, BackgroundTasks, HTTPException
from pydantic import BaseModel

from .. import anotacoes
from .. import cadastros_json as cj
from ..db import SessionLocal
from ..models import CadastroJson
from ..pesquisa_xml import normalizar
from ..registro_uso import registrar_uso

router = APIRouter(prefix="/api/cadastros", tags=["cadastros"])

LIMITE_REGISTROS_ENVIO = 2000
LIMITE_REGISTRO = 200_000  # caracteres do JSON de um registro
LIMITE_LISTA = 1000
LIMITE_BAIXAR = 2000


def _tipo(chave: str) -> cj.TipoCadastro:
    t = cj.tipo_ou_none(chave)
    if not t:
        raise HTTPException(status_code=404, detail=f"Biblioteca desconhecida: {chave}.")
    return t


def _ativos(db, tipo: cj.TipoCadastro):
    return db.query(CadastroJson).filter(CadastroJson.tipo == tipo.chave, CadastroJson.excluido.isnot(True))


def _ids(texto: str, limite: int) -> list[int]:
    try:
        lista = list(dict.fromkeys(int(x) for x in texto.split(",") if x.strip()))
    except ValueError:
        raise HTTPException(status_code=400, detail="ids inválidos (use números separados por vírgula).")
    if not lista:
        raise HTTPException(status_code=400, detail="Escolha ao menos um registro.")
    if len(lista) > limite:
        raise HTTPException(status_code=400, detail=f"No máximo {limite} registros por vez.")
    return lista


def _resumo(r: CadastroJson) -> dict:
    return {
        "id": r.id,
        "codigo": r.codigo or "",
        "nome": r.nome or "",
        "codcoligada": r.codcoligada,
        "classificacoes": cj.ler_classificacoes(r.classificacoes),
        "descricao": r.descricao or "",
        "arquivo_origem": r.arquivo_origem or "",
        "criado_em": r.criado_em.isoformat() if r.criado_em else None,
    }


@router.get("/tipos")
def tipos():
    """As bibliotecas de cadastro, com módulo, DataServer sugerido, chave e classificações sugeridas."""
    return [t.para_dict() for t in cj.TIPOS.values()]


class Envio(BaseModel):
    arquivo: str = ""
    registros: list = []
    classificacoes: list[str] = []


@router.post("/{tipo}/enviar")
def enviar(tipo: str, pedido: Envio, tarefas: BackgroundTasks):
    """Guarda os registros (sem auditoria nem e-mail), todos com as classificações escolhidas."""
    t = _tipo(tipo)
    registros = [r for r in pedido.registros if isinstance(r, dict) and r]
    if not registros:
        raise HTTPException(status_code=400, detail="Nenhum registro no JSON (esperado o formato do GET do RM).")
    if len(registros) > LIMITE_REGISTROS_ENVIO:
        raise HTTPException(status_code=413, detail=f"No máximo {LIMITE_REGISTROS_ENVIO} registros por arquivo. Divida o JSON.")
    classificacoes = cj.gravar_classificacoes(pedido.classificacoes)
    nome_arquivo = (pedido.arquivo or "colado").strip()[:255]

    adicionados, repetidos, recusados = [], [], []
    campos_limpos = 0
    db = SessionLocal()
    try:
        prontos = []
        for i, bruto in enumerate(registros, start=1):
            registro, mexidos = cj.higienizar(bruto)
            texto = json.dumps(registro, ensure_ascii=False)
            if len(texto) > LIMITE_REGISTRO:
                recusados.append({"indice": i, "motivo": "registro grande demais"})
                continue
            campos_limpos += mexidos
            prontos.append((registro, texto, cj.hash_registro(registro)))
        hashes = [h for _, _, h in prontos]
        existentes = {
            h for (h,) in _ativos(db, t).with_entities(CadastroJson.hash).filter(CadastroJson.hash.in_(hashes)).all()
        } if hashes else set()
        novos, vistos = [], set()
        for registro, texto, h in prontos:
            codigo = cj.codigo_de(t, registro)
            if h in existentes or h in vistos:
                repetidos.append({"codigo": codigo})
                continue
            vistos.add(h)
            reg = CadastroJson(
                tipo=t.chave,
                codigo=codigo[:120] or None,
                nome=cj.nome_de(t, registro)[:255] or None,
                codcoligada=cj.coligada_de(registro),
                registro=texto,
                hash=h,
                arquivo_origem=nome_arquivo,
                classificacoes=classificacoes,
            )
            db.add(reg)
            novos.append(reg)
        db.commit()
        adicionados = [{"id": r.id, "codigo": r.codigo or "", "nome": r.nome or ""} for r in novos]
    finally:
        db.close()

    tarefas.add_task(
        registrar_uso, "cadastros", "enviar",
        {"tipo": t.chave, "adicionados": len(adicionados), "repetidos": len(repetidos)},
    )
    return {
        "arquivo": nome_arquivo,
        "adicionados": adicionados,
        "repetidos": repetidos,
        "recusados": recusados,
        "campos_limpos": campos_limpos,
    }


@router.get("/{tipo}/listar")
def listar(tipo: str, tarefas: BackgroundTasks, q: str = "", classificacao: str = "", coligada: str = ""):
    """
    Registros guardados (sem o JSON), com pesquisa por código, nome e descrição (todas as
    palavras, sem acento) e filtros por classificação e por coligada (coligada=__sem__ = registro
    sem CODCOLIGADA). As contagens por classificação e por coligada respeitam a pesquisa.
    """
    t = _tipo(tipo)
    tokens = normalizar(q.strip()[:200]).split()
    db = SessionLocal()
    try:
        linhas = _ativos(db, t).order_by(CadastroJson.codigo, CadastroJson.id).with_entities(
            CadastroJson.id, CadastroJson.codigo, CadastroJson.nome, CadastroJson.codcoligada,
            CadastroJson.classificacoes, CadastroJson.descricao, CadastroJson.arquivo_origem, CadastroJson.criado_em,
        ).all()
    finally:
        db.close()

    def casa(l) -> bool:
        alvo = normalizar(" ".join(x or "" for x in (l.codigo, l.nome, l.descricao, (l.classificacoes or "").replace(cj.SEPARADOR, " "))))
        return all(tk in alvo for tk in tokens)

    pesquisados = [l for l in linhas if casa(l)]
    coligadas = Counter(l.codcoligada for l in pesquisados)
    if coligada == "__sem__":
        pesquisados = [l for l in pesquisados if l.codcoligada is None]
    elif coligada.strip():
        try:
            alvo = int(coligada)
        except ValueError:
            raise HTTPException(status_code=400, detail="Coligada inválida (use o número).")
        pesquisados = [l for l in pesquisados if l.codcoligada == alvo]
    contagem = Counter(c for l in pesquisados for c in cj.ler_classificacoes(l.classificacoes))
    sem = sum(1 for l in pesquisados if not l.classificacoes)
    if classificacao == "__sem__":
        filtrados = [l for l in pesquisados if not l.classificacoes]
    elif classificacao:
        filtrados = [l for l in pesquisados if classificacao in cj.ler_classificacoes(l.classificacoes)]
    else:
        filtrados = pesquisados
    if tokens and len(q.strip()) >= 3:
        tarefas.add_task(registrar_uso, "cadastros", "pesquisar", {"tipo": t.chave, "busca": q.strip()[:100], "total": len(filtrados)})
    return {
        "total": len(filtrados),
        "total_geral": len(linhas),
        "classificacoes": [{"nome": n, "total": c} for n, c in sorted(contagem.items(), key=lambda x: x[0].lower())],
        "sem_classificacao": sem,
        "coligadas": [
            {"coligada": c, "total": n}
            for c, n in sorted(coligadas.items(), key=lambda x: (x[0] is None, x[0] or 0))
        ],
        "registros": [_resumo(l) for l in filtrados[:LIMITE_LISTA]],
    }


@router.get("/{tipo}/registros")
def registros(tipo: str, ids: str, tarefas: BackgroundTasks):
    """O JSON dos registros pedidos, na ordem pedida (para o corpo do envio ou para baixar)."""
    t = _tipo(tipo)
    lista = _ids(ids, LIMITE_BAIXAR)
    db = SessionLocal()
    try:
        achados = {r.id: r for r in _ativos(db, t).filter(CadastroJson.id.in_(lista)).all()}
    finally:
        db.close()
    faltando = [i for i in lista if i not in achados]
    if faltando:
        raise HTTPException(status_code=404, detail=f"Registro não encontrado: {faltando[0]}.")
    tarefas.add_task(registrar_uso, "cadastros", "usar", {"tipo": t.chave, "total": len(lista)})
    return {"registros": [json.loads(achados[i].registro) for i in lista]}


@router.get("/{tipo}/{registro_id}")
def detalhe(tipo: str, registro_id: int):
    t = _tipo(tipo)
    db = SessionLocal()
    try:
        r = _ativos(db, t).filter(CadastroJson.id == registro_id).first()
    finally:
        db.close()
    if not r:
        raise HTTPException(status_code=404, detail="Registro não encontrado.")
    return {**_resumo(r), "registro": json.loads(r.registro)}


class Cadastro(BaseModel):
    descricao: str | None = None
    classificacoes: list[str] = []


@router.patch("/{tipo}/{registro_id}")
def cadastrar(tipo: str, registro_id: int, pedido: Cadastro, tarefas: BackgroundTasks):
    """Descrição e classificações (o JSON do RM não muda aqui)."""
    t = _tipo(tipo)
    db = SessionLocal()
    try:
        r = _ativos(db, t).filter(CadastroJson.id == registro_id).first()
        if not r:
            raise HTTPException(status_code=404, detail="Registro não encontrado.")
        r.descricao = anotacoes.limpar(pedido.descricao, anotacoes.LIMITE_DESCRICAO)
        r.classificacoes = cj.gravar_classificacoes(pedido.classificacoes)
        db.commit()
        saida = _resumo(r)
    finally:
        db.close()
    tarefas.add_task(registrar_uso, "cadastros", "cadastrar", {"tipo": t.chave, "id": registro_id})
    return saida


@router.delete("/{tipo}/{registro_id}")
def excluir(tipo: str, registro_id: int, tarefas: BackgroundTasks):
    """Exclusão reversível: marca como excluído (a linha fica no banco)."""
    t = _tipo(tipo)
    db = SessionLocal()
    try:
        r = _ativos(db, t).filter(CadastroJson.id == registro_id).first()
        if not r:
            raise HTTPException(status_code=404, detail="Registro não encontrado.")
        r.excluido = True
        r.excluido_em = datetime.utcnow()
        db.commit()
    finally:
        db.close()
    tarefas.add_task(registrar_uso, "cadastros", "excluir", {"tipo": t.chave, "id": registro_id})
    return {"id": registro_id, "excluido": True}
