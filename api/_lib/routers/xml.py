"""
Rotas da API para o buscador e higienizador de XML / MIT 41.

Este arquivo NÃO é um entrypoint da Vercel -- é um módulo comum,
importado pelo api/index.py através de app.include_router(). Toda a
lógica pesada (limpeza de XML) mora em xml_cleaner.py; aqui só
orquestra: recebe a requisição, chama a lógica, devolve a resposta.
"""

import re
import unicodedata
from datetime import datetime
from urllib.parse import quote

from fastapi import APIRouter, BackgroundTasks, HTTPException, Response, UploadFile, File
from pydantic import BaseModel

from .. import anotacoes, config, grupos_xml
from .. import modulos as mod
from ..xml_cleaner import limpar_xml
from ..mit41.parser import parsear_mit41, separar_movimentos
from ..mit41.matcher import sugerir_grupos
from ..mit41.analise import Candidato, MovimentoMit, analisar, movimentos_de_subprocessos, movimentos_de_texto
from ..mit41.pre_processador import (
    pre_processar_documento,
    montar_campos_para_matcher,
    gerar_texto_para_ponte,
    extrair_indice_de_tabelas,
)
from ..pesquisa_xml import ItemXml, LIMITE_RESULTADOS, indice_base_fixa, pesquisar
from ..regras_xml import regra_da_biblioteca, regra_de_conteudo
from ..registro_uso import registrar_uso
from ..db import SessionLocal
from ..models import XmlPersonalizado

router = APIRouter(prefix="/api/xml", tags=["xml"])

BIBLIOTECA = "xml"


def _cadastro(notas: dict, chave: str) -> dict:
    """Nome amigável e descrição (finalidade) cadastrados pelo analista para um XML."""
    n = notas.get(chave)
    return {"nome_amigavel": (n and n.nome) or "", "descricao": (n and n.descricao) or ""}


def _nome_limpo(nome_original: str | None) -> str:
    """'arquivo.xml' -> 'arquivo_LIMPO.xml' (só tira a última extensão)."""
    base = (nome_original or "arquivo").rsplit(".", 1)[0] or "arquivo"
    return base + "_LIMPO.xml"


def _resposta_download_xml(conteudo: str, nome_saida: str, campos_zerados: int) -> Response:
    """
    Monta a resposta de download. O nome vai em dois formatos: um ASCII
    simples (fallback) e o "filename*" do RFC 5987 com o nome real em
    UTF-8. Antes o nome ia cru no header -- qualquer caractere fora do
    Latin-1 (ex: travessão "—") derrubava a rota com erro 500, e aspas no
    nome quebravam o header.
    """
    nome_ascii = (
        unicodedata.normalize("NFKD", nome_saida).encode("ascii", "ignore").decode("ascii")
    )
    nome_ascii = re.sub(r'[^A-Za-z0-9._ ()-]', "_", nome_ascii) or "arquivo_LIMPO.xml"
    return Response(
        content=conteudo,
        media_type="application/xml",
        headers={
            "Content-Disposition": (
                f"attachment; filename=\"{nome_ascii}\"; filename*=UTF-8''{quote(nome_saida)}"
            ),
            "X-Campos-Zerados": str(campos_zerados),
        },
    )


_LIMITE_TEXTO = 2_000_000
_MSG_LIMITE = "Arquivo muito grande (limite de ~2MB de texto pra esse tipo de envio)."


class TextoMit41(BaseModel):
    texto: str


@router.post("/sugerir-grupo")
def sugerir_grupo_por_mit41(corpo: TextoMit41, tarefas: BackgroundTasks):
    """
    Recebe um trecho colado da saída do interpretador de MIT 41 -- pode
    ser UM movimento ou o documento INTEIRO com vários -- separa cada
    [INICIO_MOVIMENTO]...[FIM_MOVIMENTO], extrai os campos de cada um, e
    devolve sugestões de grupo por movimento.
    """
    blocos = separar_movimentos(corpo.texto)
    resultados = []
    for bloco in blocos:
        campos = parsear_mit41(bloco)
        if not campos:
            continue
        resultados.append(
            {
                "nome_movimento": campos.get("NOME_MOVIMENTO"),
                "campos_extraidos": campos,
                "sugestoes": sugerir_grupos(campos),
            }
        )

    if not resultados:
        raise HTTPException(
            status_code=400,
            detail="Não consegui reconhecer nenhum campo nesse texto. Confirma se é a saída do interpretador de MIT 41.",
        )
    tarefas.add_task(registrar_uso, "mit41", "sugerir-grupo", {"total_movimentos": len(resultados)})

    return {"movimentos": resultados}


class SugestaoCorrigida(BaseModel):
    sugerido: str | None = None  # 1ª sugestão do matcher (None = não sugeriu nada)
    escolhido: str  # grupo que o analista de fato escolheu
    nome_movimento: str | None = None


@router.post("/sugestao-corrigida")
def registrar_sugestao_corrigida(corpo: SugestaoCorrigida, tarefas: BackgroundTasks):
    """
    Registra no log de uso quando o analista escolhe um grupo diferente da
    1ª sugestão do matcher -- insumo pra ajustar o dicionário de sinônimos
    (mit41/sinonimos.py) depois. Guarda só o nome do movimento, nunca o
    texto do documento.
    """
    if not config.grupo_existe(corpo.escolhido):
        raise HTTPException(status_code=404, detail=f"Grupo '{corpo.escolhido}' não encontrado.")
    if corpo.sugerido == corpo.escolhido:
        return {"registrado": False}  # concordou com a sugestão: nada a aprender
    tarefas.add_task(
        registrar_uso,
        "mit41",
        "sugestao-corrigida",
        {
            "sugerido": corpo.sugerido,
            "escolhido": corpo.escolhido,
            "nome_movimento": (corpo.nome_movimento or "")[:200],
        },
    )
    return {"registrado": True}


def _ler_pdf_mit(conteudo_bytes: bytes) -> tuple[str, list]:
    """Texto e tabelas de um PDF de MIT 41 (HTTP 400 se não der para ler)."""
    import pdfplumber
    import io

    try:
        with pdfplumber.open(io.BytesIO(conteudo_bytes)) as pdf:
            texto = "\n".join(pagina.extract_text() or "" for pagina in pdf.pages)
            tabelas = []
            for pagina in pdf.pages:
                tabelas.extend(pagina.extract_tables())
    except Exception:
        raise HTTPException(
            status_code=400,
            detail="Não consegui ler esse arquivo como PDF. Confirma se o arquivo não está corrompido.",
        )

    if not texto.strip():
        raise HTTPException(
            status_code=400,
            detail="O PDF não retornou texto (pode ser um PDF escaneado/imagem, sem texto selecionável).",
        )
    return texto, tabelas


@router.post("/pre-processar-mit41")
async def pre_processar_mit41_bruto(arquivo: UploadFile = File(...)):
    """
    Recebe o PDF BRUTO de um documento MIT 41, extrai o texto e separa a
    estrutura confiável via regras puras.
    """
    texto, tabelas = _ler_pdf_mit(await arquivo.read())
    indice = extrair_indice_de_tabelas(tabelas)
    subprocessos = pre_processar_documento(texto, indice_pre_extraido=indice)
    try:
        registrar_uso("mit41", "pre-processar", {"total_subprocessos": len(subprocessos)})
    except Exception:
        pass

    return {
        "texto_para_ponte": gerar_texto_para_ponte(subprocessos),
        "subprocessos": _subprocessos_para_tela(subprocessos),
    }


def _subprocessos_para_tela(subprocessos) -> list[dict]:
    return [
        {
            "numero": sp.numero,
            "titulo": sp.titulo,
            "processo_relacionado": sp.processo_relacionado,
            "texto_as_is": sp.texto_as_is,
            "texto_to_be": sp.texto_to_be,
            "gap": sp.gap,
            "campos_que_precisam_de_ia": [
                "EFEITO_ESTOQUE", "EFEITO_FINANCEIRO", "DOCUMENTO_FISCAL",
                "CONTABILIZACAO", "REGRAS",
            ] if sp.texto_to_be else [],
            "sugestao_aproximada": sugerir_grupos(montar_campos_para_matcher(sp)),
        }
        for sp in subprocessos
    ]


# --- Análise da MIT 41 inteira x biblioteca ----------------------------------

_LIMITE_PDF = 15_000_000
_MAX_PERSONALIZADOS_ANALISE = 300


def _candidatos_personalizados() -> list[Candidato]:
    """XMLs contribuídos (não excluídos) que forem de parâmetros de movimento."""
    extras: list[Candidato] = []
    try:
        db = SessionLocal()
        try:
            registros = (
                db.query(XmlPersonalizado)
                .filter(XmlPersonalizado.excluido.isnot(True))
                .order_by(XmlPersonalizado.criado_em.desc())
                .limit(_MAX_PERSONALIZADOS_ANALISE)
                .all()
            )
            for p in registros:
                conteudo = p.conteudo_original or p.conteudo_limpo or ""
                try:
                    regra = regra_de_conteudo(conteudo.encode("utf-8"))
                except ValueError:
                    continue
                extras.append(Candidato(p.grupo, p.nome_arquivo, regra, id=p.id))
        finally:
            db.close()
    except Exception:
        pass  # sem banco, analisa só com a biblioteca fixa
    return extras


def _responder_analise(movimentos: list[MovimentoMit], tarefas: BackgroundTasks, origem: str) -> dict:
    if not movimentos:
        raise HTTPException(
            status_code=400,
            detail="Não encontrei nenhum movimento nesse texto. Envie a MIT 41 (PDF ou texto) "
                   "ou a saída do interpretador com [INICIO_MOVIMENTO].",
        )
    resultado = analisar(movimentos, extras=_candidatos_personalizados())
    tarefas.add_task(registrar_uso, "mit41", "analisar", {"origem": origem, **resultado["resumo"]})
    return resultado


@router.post("/analisar-mit41")
def analisar_mit41_texto(corpo: TextoMit41, tarefas: BackgroundTasks):
    """
    Analisa a MIT 41 inteira (texto bruto ou saída do interpretador): o que
    cada movimento pede, qual XML da biblioteca atende, o que ajustar e a
    ficha de criação dos que faltam. Só leitura; nada é gravado.
    """
    if len(corpo.texto) > _LIMITE_TEXTO:
        raise HTTPException(status_code=413, detail=_MSG_LIMITE)
    return _responder_analise(movimentos_de_texto(corpo.texto), tarefas, "texto")


@router.post("/analisar-mit41-pdf")
async def analisar_mit41_pdf(tarefas: BackgroundTasks, arquivo: UploadFile = File(...)):
    """Mesma análise, a partir do PDF da MIT 41."""
    conteudo = await arquivo.read()
    if len(conteudo) > _LIMITE_PDF:
        raise HTTPException(status_code=413, detail="PDF muito grande (limite de 15 MB).")
    texto, tabelas = _ler_pdf_mit(conteudo)
    subprocessos = pre_processar_documento(texto, indice_pre_extraido=extrair_indice_de_tabelas(tabelas))
    return _responder_analise(movimentos_de_subprocessos(subprocessos), tarefas, "pdf")


# --- Hub MIT 41: interpretador + análise numa chamada só -----------------------

def _responder_hub(subprocessos, movimentos: list[MovimentoMit], tarefas: BackgroundTasks, origem: str) -> dict:
    """Subprocessos (AS IS/TO BE/GAP, sugestão de grupo) + análise x biblioteca, do mesmo texto."""
    # O interpretador devolve um item vazio ("título não identificado") quando não acha nada.
    subprocessos = [sp for sp in subprocessos if sp.numero or sp.texto_to_be]
    if not subprocessos and not movimentos:
        raise HTTPException(
            status_code=400,
            detail="Não encontrei nenhum subprocesso nem movimento. Envie a MIT 41 (PDF ou texto) "
                   "ou a saída do interpretador com [INICIO_MOVIMENTO].",
        )
    analise = analisar(movimentos, extras=_candidatos_personalizados()) if movimentos else None
    tarefas.add_task(registrar_uso, "mit41", "hub", {
        "origem": origem, "subprocessos": len(subprocessos), **(analise["resumo"] if analise else {}),
    })
    return {
        "analise": analise,
        "subprocessos": _subprocessos_para_tela(subprocessos),
        "texto_para_ponte": gerar_texto_para_ponte(subprocessos) if subprocessos else "",
    }


@router.post("/hub-mit41")
def hub_mit41_texto(corpo: TextoMit41, tarefas: BackgroundTasks):
    """Hub da MIT 41 a partir de texto (MIT colada ou saída do interpretador)."""
    if len(corpo.texto) > _LIMITE_TEXTO:
        raise HTTPException(status_code=413, detail=_MSG_LIMITE)
    return _responder_hub(pre_processar_documento(corpo.texto), movimentos_de_texto(corpo.texto), tarefas, "texto")


@router.post("/hub-mit41-pdf")
async def hub_mit41_pdf(tarefas: BackgroundTasks, arquivo: UploadFile = File(...)):
    """Hub da MIT 41 a partir do PDF: lê o PDF uma vez e devolve interpretação + análise."""
    conteudo = await arquivo.read()
    if len(conteudo) > _LIMITE_PDF:
        raise HTTPException(status_code=413, detail="PDF muito grande (limite de 15 MB).")
    texto, tabelas = _ler_pdf_mit(conteudo)
    subprocessos = pre_processar_documento(texto, indice_pre_extraido=extrair_indice_de_tabelas(tabelas))
    return _responder_hub(subprocessos, movimentos_de_subprocessos(subprocessos), tarefas, "pdf")


@router.post("/limpar-avulso")
async def limpar_xml_avulso(tarefas: BackgroundTasks, arquivo: UploadFile = File(...)):
    """Higieniza um XML enviado na hora, SEM salvar no banco ou disco."""
    conteudo_bytes = await arquivo.read()
    try:
        conteudo_original = conteudo_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise HTTPException(
            status_code=400,
            detail="Arquivo não parece ser um XML de texto válido (falha ao decodificar).",
        )

    if len(conteudo_original) > _LIMITE_TEXTO:
        raise HTTPException(status_code=400, detail=_MSG_LIMITE)

    xml_limpo, campos_zerados = limpar_xml(conteudo_original)

    tarefas.add_task(registrar_uso, "xml", "limpar-avulso", {"campos_zerados": campos_zerados})

    return _resposta_download_xml(xml_limpo, _nome_limpo(arquivo.filename), campos_zerados)


@router.post("/enviar")
async def enviar_xml_personalizado(grupo: str, arquivo: UploadFile = File(...)):
    """
    Recebe um XML de referência do usuário e guarda higienizado no banco. O mesmo
    conteúdo no mesmo grupo (não excluído) não duplica: devolve o id que já existe,
    com "ja_existia": true. Grupo que o dicionário não tem, mas é um código de grupo
    (ex.: 5.2), é criado ("grupo_criado": true).
    """
    if not grupos_xml.existe(grupo) and not grupos_xml.RE_GRUPO.match(grupo or ""):
        raise HTTPException(status_code=404, detail=f"Grupo '{grupo}' não encontrado.")

    conteudo_bytes = await arquivo.read()
    try:
        conteudo_original = conteudo_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise HTTPException(
            status_code=400,
            detail="Arquivo não parece ser um XML de texto válido (falha ao decodificar).",
        )

    if len(conteudo_original) > _LIMITE_TEXTO:
        raise HTTPException(status_code=400, detail=_MSG_LIMITE)

    xml_limpo, campos_zerados = limpar_xml(conteudo_original)
    # Grupo que o dicionário ainda não tem (ex.: 5.2): cria, depois de validar o arquivo.
    grupo_criado = grupos_xml.criar_se_novo(grupo)

    db = SessionLocal()
    try:
        # O mesmo XML de novo no mesmo grupo (ex.: a carga em lote repetida) não duplica.
        existente = (
            db.query(XmlPersonalizado.id)
            .filter(
                XmlPersonalizado.grupo == grupo,
                XmlPersonalizado.conteudo_original == conteudo_original,
                XmlPersonalizado.excluido.isnot(True),
            )
            .first()
        )
        if existente:
            return {
                "id": existente.id, "arquivo": arquivo.filename, "campos_zerados": campos_zerados,
                "ja_existia": True, "grupo_criado": grupo_criado,
            }
        registro = XmlPersonalizado(
            grupo=grupo,
            nome_arquivo=arquivo.filename or "sem_nome.xml",
            conteudo_original=conteudo_original,
            conteudo_limpo=xml_limpo,
            campos_zerados=campos_zerados,
        )
        db.add(registro)
        db.commit()
        db.refresh(registro)
        novo_id = registro.id
    finally:
        db.close()

    try:
        registrar_uso("xml", "enviar-personalizado", {"grupo": grupo, "arquivo": arquivo.filename})
    except Exception:
        pass

    return {
        "id": novo_id, "arquivo": arquivo.filename, "campos_zerados": campos_zerados,
        "ja_existia": False, "grupo_criado": grupo_criado,
    }


@router.get("/baixar-personalizado/{xml_id}")
def baixar_xml_personalizado(xml_id: int):
    """Baixa a versão já higienizada de um XML personalizado pelo ID."""
    db = SessionLocal()
    try:
        registro = (
            db.query(XmlPersonalizado)
            .filter(XmlPersonalizado.id == xml_id, XmlPersonalizado.excluido.isnot(True))
            .first()
        )
    finally:
        db.close()

    if not registro:
        raise HTTPException(status_code=404, detail="XML personalizado não encontrado.")

    return _resposta_download_xml(
        registro.conteudo_limpo or "",
        _nome_limpo(registro.nome_arquivo),
        registro.campos_zerados or 0,
    )


@router.get("/regra")
def regra_de_negocio(grupo: str | None = None, arquivo: str | None = None, id: int | None = None):
    """
    Regra de negócio de um XML (o que o movimento faz no estoque, financeiro,
    fiscal, orçamento...): da biblioteca fixa (grupo + arquivo) ou de um XML
    personalizado (id). Só leitura.
    """
    if id is not None:
        db = SessionLocal()
        try:
            registro = (
                db.query(XmlPersonalizado)
                .filter(XmlPersonalizado.id == id, XmlPersonalizado.excluido.isnot(True))
                .first()
            )
        finally:
            db.close()
        if not registro:
            raise HTTPException(status_code=404, detail="XML personalizado não encontrado.")
        try:
            regra = regra_de_conteudo((registro.conteudo_original or registro.conteudo_limpo or "").encode("utf-8"))
        except ValueError as e:
            raise HTTPException(status_code=422, detail=str(e))
        return {"grupo": registro.grupo, "arquivo": registro.nome_arquivo, "regra": regra.para_dict()}

    if not grupo or not arquivo:
        raise HTTPException(status_code=400, detail="Informe grupo e arquivo, ou o id do XML personalizado.")
    regra = regra_da_biblioteca(grupo, arquivo)
    if regra is None:
        raise HTTPException(status_code=404, detail="XML não encontrado ou não é de parâmetros de movimento.")
    return {"grupo": grupo, "arquivo": arquivo, "regra": regra.para_dict()}


@router.delete("/personalizado/{xml_id}")
def excluir_xml_personalizado(xml_id: int):
    """
    Exclusão REVERSÍVEL de um XML contribuído: marca como excluído, sem
    apagar a linha. Só mexe em xml_personalizado -- os XMLs fixos da base
    não têm id nem passam por aqui.
    """
    db = SessionLocal()
    try:
        registro = (
            db.query(XmlPersonalizado)
            .filter(XmlPersonalizado.id == xml_id, XmlPersonalizado.excluido.isnot(True))
            .first()
        )
        if not registro:
            raise HTTPException(status_code=404, detail="XML personalizado não encontrado.")
        registro.excluido = True
        registro.excluido_em = datetime.utcnow()
        grupo, nome = registro.grupo, registro.nome_arquivo
        db.commit()
    finally:
        db.close()

    try:
        registrar_uso("xml", "excluir-personalizado", {"id": xml_id, "grupo": grupo, "arquivo": nome})
    except Exception:
        pass

    return {"id": xml_id, "excluido": True}


@router.get("/grupos")
def listar_grupos(response: Response):
    """Devolve os grupos de movimento: os fixos e os criados pelos analistas (fixo=false)."""
    # Os analistas criam grupos ao enviar XMLs: a lista não pode ficar em cache.
    response.headers["Cache-Control"] = "no-store"
    return [
        {
            "codigo": codigo,
            "label": info["label"],
            "descricao": info.get("descricao"),
            "modulos": mod.do_grupo_xml(codigo),
            "fixo": info["fixo"],
        }
        for codigo, info in grupos_xml.todos().items()
    ]


@router.get("/pesquisar")
def pesquisar_global(tarefas: BackgroundTasks, q: str = "", modulo: str = ""):
    """
    Pesquisa por código, nome e descrição cadastrada em TODOS os grupos de uma vez
    (ou só nos grupos do módulo escolhido; hoje todos os grupos são de Compras, Estoque e
    Faturamento).
    """
    consulta = q.strip()[:200]
    if not consulta:
        return {"q": "", "total": 0, "resultados": []}
    if modulo and not mod.existe(modulo):
        raise HTTPException(status_code=422, detail=f"Módulo desconhecido: {modulo}.")

    personalizados = []
    try:
        db = SessionLocal()
        try:
            # Só as colunas leves: nunca carrega o conteúdo (Text) dos XMLs.
            linhas = db.query(
                XmlPersonalizado.id, XmlPersonalizado.grupo, XmlPersonalizado.nome_arquivo
            ).filter(XmlPersonalizado.excluido.isnot(True)).all()
            validos = set(grupos_xml.todos())
            personalizados = [
                ItemXml(grupo=l.grupo, nome=l.nome_arquivo or "", personalizado=True, id=l.id)
                for l in linhas
                if l.grupo in validos
            ]
        finally:
            db.close()
    except Exception:
        pass  # sem banco, a pesquisa segue só com os XMLs fixos

    notas = anotacoes.todas(BIBLIOTECA)
    textos = {c: f"{n.nome or ''} {n.descricao or ''}" for c, n in notas.items()}
    achados = pesquisar(consulta, personalizados, textos, mod.grupos_xml(modulo))
    resultados = [
        {
            "grupo": i.grupo,
            "codigo": i.codigo,
            "nome": i.nome,
            "personalizado": i.personalizado,
            "modulos": mod.do_grupo_xml(i.grupo),
            **_cadastro(notas, i.chave),
            **({"id": i.id} if i.personalizado else {}),
        }
        for i in achados[:LIMITE_RESULTADOS]
    ]
    if len(consulta) >= 3:
        tarefas.add_task(
            registrar_uso, "xml", "pesquisar", {"busca": consulta, "modulo": modulo, "total_encontrado": len(achados)}
        )

    return {"q": consulta, "total": len(achados), "resultados": resultados}


@router.get("/buscar")
def buscar_arquivos(tarefas: BackgroundTasks, grupo: str, busca: str = ""):
    """Lista os XMLs de um grupo, filtrando opcionalmente por nome."""
    if not grupos_xml.existe(grupo):
        raise HTTPException(status_code=404, detail=f"Grupo '{grupo}' não encontrado.")

    termo = busca.strip().lower()
    arquivos_pasta: list[str] = []
    if config.grupo_existe(grupo):  # grupo fixo: tem a pasta da base; os criados só têm o banco
        pasta = config.pasta_do_grupo(grupo)
        if not pasta.exists():
            raise HTTPException(
                status_code=404,
                detail=f"Pasta do grupo '{grupo}' não existe no servidor.",
            )
        arquivos_pasta = sorted(
            f.name
            for f in pasta.iterdir()
            if f.suffix.lower() == ".xml" and termo in f.stem.lower()
        )

    personalizados = []
    try:
        db = SessionLocal()
        try:
            consulta = db.query(XmlPersonalizado).filter(
                XmlPersonalizado.grupo == grupo, XmlPersonalizado.excluido.isnot(True)
            )
            if termo:
                # Escapa os curingas do LIKE: "_" é comum em nome de arquivo
                # e, sem escape, casaria com qualquer caractere.
                termo_like = termo.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
                consulta = consulta.filter(
                    XmlPersonalizado.nome_arquivo.ilike(f"%{termo_like}%", escape="\\")
                )
            personalizados = [
                {"id": p.id, "nome": p.nome_arquivo, "personalizado": True}
                for p in consulta.order_by(XmlPersonalizado.criado_em.desc()).all()
            ]
        finally:
            db.close()
    except Exception:
        pass

    notas = anotacoes.todas(BIBLIOTECA)
    resultado = [
        {"nome": nome, "personalizado": False, **_cadastro(notas, f"{grupo}/{nome}")} for nome in arquivos_pasta
    ] + [{**p, **_cadastro(notas, f"id:{p['id']}")} for p in personalizados]
    tarefas.add_task(registrar_uso, "xml", "buscar", {"grupo": grupo, "busca": termo, "total_encontrado": len(resultado)})

    return {"grupo": grupo, "arquivos": resultado}


class CadastroXml(BaseModel):
    grupo: str | None = None  # XML da biblioteca fixa: grupo + arquivo
    arquivo: str | None = None
    id: int | None = None  # XML enviado pelos analistas
    nome: str | None = None  # nome amigável (o arquivo continua com o nome original)
    descricao: str | None = None  # finalidade do XML


@router.put("/cadastro")
def cadastrar_xml(pedido: CadastroXml, tarefas: BackgroundTasks):
    """Nome amigável e finalidade de um XML da biblioteca (vazio = sem cadastro)."""
    if pedido.id is not None:
        db = SessionLocal()
        try:
            existe = db.query(XmlPersonalizado.id).filter(
                XmlPersonalizado.id == pedido.id, XmlPersonalizado.excluido.isnot(True)
            ).first()
        finally:
            db.close()
        if not existe:
            raise HTTPException(status_code=404, detail="XML personalizado não encontrado.")
        chave = f"id:{pedido.id}"
    else:
        if not pedido.grupo or not pedido.arquivo or not config.grupo_existe(pedido.grupo):
            raise HTTPException(status_code=400, detail="Informe grupo e arquivo, ou o id do XML personalizado.")
        if not any(i.grupo == pedido.grupo and i.nome == pedido.arquivo for i in indice_base_fixa()):
            raise HTTPException(status_code=404, detail="Arquivo não encontrado.")
        chave = f"{pedido.grupo}/{pedido.arquivo}"
    nota = anotacoes.gravar(BIBLIOTECA, chave, pedido.nome, pedido.descricao, None, [])
    tarefas.add_task(registrar_uso, "xml", "cadastrar", {"chave": chave})
    return {"chave": chave, "nome_amigavel": nota.nome or "", "descricao": nota.descricao or ""}


@router.post("/limpar")
def limpar_arquivo(tarefas: BackgroundTasks, grupo: str, arquivo: str):
    """Higieniza um XML específico da base fixa e devolve para download."""
    if not config.grupo_existe(grupo):
        raise HTTPException(status_code=404, detail=f"Grupo '{grupo}' não encontrado.")

    pasta = config.pasta_do_grupo(grupo).resolve()
    caminho = (pasta / arquivo).resolve()
    # "arquivo" vem da URL: sem essa checagem, um nome tipo "../outra_pasta/x.xml"
    # (ou caminho absoluto) lia qualquer .xml do servidor fora da pasta do grupo.
    if (
        caminho.parent != pasta
        or not caminho.is_file()
        or caminho.suffix.lower() != ".xml"
    ):
        raise HTTPException(status_code=404, detail="Arquivo não encontrado.")

    try:
        conteudo_original = caminho.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        raise HTTPException(
            status_code=400,
            detail="Arquivo da base não está em UTF-8 -- não foi possível higienizar.",
        )
    xml_limpo, campos_zerados = limpar_xml(conteudo_original)

    tarefas.add_task(registrar_uso, "xml", "limpar", {"grupo": grupo, "arquivo": arquivo, "campos_zerados": campos_zerados})

    return _resposta_download_xml(xml_limpo, _nome_limpo(caminho.name), campos_zerados)