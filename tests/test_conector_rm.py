"""
Testes do conector local (public/conector/conector_rm.py), com um RM falso
rodando em outra thread. Nada sai da máquina.
"""

import base64
import importlib.util
import json
import socket
import sys
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

_ARQ = Path(__file__).resolve().parent.parent / "public" / "conector" / "conector_rm.py"
_spec = importlib.util.spec_from_file_location("conector_rm", _ARQ)
conector = importlib.util.module_from_spec(_spec)
sys.modules["conector_rm"] = conector  # dataclass precisa achar o módulo
_spec.loader.exec_module(conector)

ORIGEM = "https://acelerador.exemplo.com"
_porta_rm_falso = [0]  # porta do RM falso da fixture "ambiente"
SENHA = "s3nh@-secreta"


class _RmFalso(BaseHTTPRequestHandler):
    recebidos: list = []
    instavel = 0

    def log_message(self, *a):
        pass

    def _tratar(self):
        tamanho = int(self.headers.get("Content-Length") or 0)
        corpo = self.rfile.read(tamanho) if tamanho else b""
        _RmFalso.recebidos.append({
            "metodo": self.command, "caminho": self.path,
            "auth": self.headers.get("Authorization"), "corpo": json.loads(corpo) if corpo else None,
            "coligada": self.headers.get("CODCOLIGADA"), "alias": self.headers.get("Alias"),
        })
        if "/grande" in self.path:  # resposta de ~3 MB: passava do limite antigo (2 MB)
            status, resp = 200, {"messages": [], "data": [{"CODCOLIGADA": 1, "CODTRIBUTO": f"T{i}", "DESCRICAO": "x" * 280}
                                                         for i in range(10_000)]}
        elif "/instavel" in self.path:
            _RmFalso.instavel += 1
            status, resp = (503, {"message": "ocupado"}) if _RmFalso.instavel == 1 else (200, {"data": [{"ok": 1}]})
        elif "/lento" in self.path or (corpo and b'"lento"' in corpo):
            time.sleep(0.3)
            status, resp = 200, {"data": [{"ok": 1}]}
        elif "/erro-negocio" in self.path:
            status, resp = 200, {"messages": [{"code": "0007", "type": "error", "detail": "x"}], "data": None}
        elif "ruim" in self.path or (corpo and b'"ruim"' in corpo):
            status, resp = 500, {"message": "Campo CODACESSO inválido"}
        elif self.path.endswith("/naoexiste"):
            status, resp = 404, {"message": "Registro não encontrado"}
        else:
            status, resp = 200, {"data": [{"CODUSUARIO": "ana"}], "length": 1}
        dados = json.dumps(resp).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(dados)))
        self.end_headers()
        self.wfile.write(dados)

    do_GET = do_POST = do_PUT = do_DELETE = _tratar


def _subir(servidor):
    t = threading.Thread(target=servidor.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
    t.start()
    return servidor


@pytest.fixture()
def ambiente():
    _RmFalso.recebidos = []
    _RmFalso.instavel = 0
    rm = _subir(ThreadingHTTPServer(("127.0.0.1", 0), _RmFalso))
    cfg = conector.Config(rm=f"http://127.0.0.1:{rm.server_address[1]}", token="ABCD1234",
                          origens=(ORIGEM,), timeout=5, detectar_local=False)
    _porta_rm_falso[0] = rm.server_address[1]
    srv = _subir(conector.criar_servidor(cfg, 0))
    yield cfg, f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()
    rm.shutdown()


def _chamar(base, rota, corpo=None, token="ABCD1234", origem=ORIGEM, metodo=None):
    dados = json.dumps(corpo).encode() if corpo is not None else None
    req = urllib.request.Request(base + rota, data=dados, method=metodo or ("POST" if dados else "GET"))
    if token:
        req.add_header("X-Conector-Token", token)
    if origem:
        req.add_header("Origin", origem)
    if dados:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, dict(r.headers), json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        corpo_erro = e.read()
        return e.code, dict(e.headers), json.loads(corpo_erro) if corpo_erro else {}


def test_status_com_codigo_certo(ambiente):
    cfg, base = ambiente
    status, cab, dados = _chamar(base, "/status")
    assert status == 200 and dados["conector"] and dados["rm"] == cfg.rm
    assert cab["Access-Control-Allow-Origin"] == ORIGEM


def test_codigo_errado_ou_origem_estranha_sao_barrados(ambiente):
    _, base = ambiente
    status, _, dados = _chamar(base, "/status", token="ERRADO")
    assert status == 401 and dados["conector"] is True and dados["como_corrigir"]
    status, cab, _ = _chamar(base, "/status", origem="https://site-malicioso.com")
    assert status == 403 and "Access-Control-Allow-Origin" not in cab


def test_preflight_cors_e_rede_privada(ambiente):
    _, base = ambiente
    status, cab, _ = _chamar(base, "/rm", token=None, metodo="OPTIONS")
    assert status == 204
    assert cab["Access-Control-Allow-Private-Network"] == "true"
    assert "X-Conector-Token" in cab["Access-Control-Allow-Headers"]
    status, _, _ = _chamar(base, "/rm", token=None, origem="https://outro.com", metodo="OPTIONS")
    assert status == 403


def test_get_repassa_autenticacao_e_parametros(ambiente):
    _, base = ambiente
    status, _, r = _chamar(base, "/rm", {
        "metodo": "GET", "caminho": "/rmsrestdataserver/rest/GlbUsuarioData",
        "parametros": {"filter": "CODUSUARIO = 'ana'"}, "usuario": "mestre", "senha": SENHA,
    })
    assert status == 200 and r["ok"] and r["status"] == 200
    assert r["corpo"]["data"][0]["CODUSUARIO"] == "ana"
    rec = _RmFalso.recebidos[-1]
    assert rec["metodo"] == "GET" and "filter=CODUSUARIO%20%3D%20%27ana%27" in rec["caminho"]
    assert base64.b64decode(rec["auth"].split()[1]).decode() == f"mestre:{SENHA}"


@pytest.mark.parametrize("metodo", ["POST", "PUT", "DELETE"])
def test_post_put_delete(ambiente, metodo):
    _, base = ambiente
    corpo = {"CODUSUARIO": "ana", "NOME": "Ana"}
    caminho = "/rmsrestdataserver/rest/GlbUsuarioData" + ("" if metodo == "POST" else "/ana")
    status, _, r = _chamar(base, "/rm", {"metodo": metodo, "caminho": caminho, "corpo": corpo,
                                         "usuario": "mestre", "senha": SENHA})
    assert status == 200 and r["ok"]
    rec = _RmFalso.recebidos[-1]
    assert rec["metodo"] == metodo
    assert rec["corpo"] == (None if metodo == "DELETE" else corpo)


def test_erro_do_rm_volta_com_dica(ambiente):
    _, base = ambiente
    _, _, r = _chamar(base, "/rm", {"metodo": "GET", "caminho": "/rmsrestdataserver/rest/GlbUsuarioData/naoexiste",
                                    "usuario": "mestre", "senha": SENHA})
    assert r["ok"] is False and r["status"] == 404 and "chave" in r["dica"]


@pytest.mark.parametrize("caminho", [
    "http://outro-host/rmsrestdataserver/rest/X",
    "//outro-host/rmsrestdataserver/rest/X",
    "/rmsrestdataserver/../admin",
    "/outra/coisa",
    "rmsrestdataserver/rest/X",
])
def test_nao_e_proxy_aberto(ambiente, caminho):
    _, base = ambiente
    status, _, r = _chamar(base, "/rm", {"metodo": "GET", "caminho": caminho, "usuario": "u", "senha": "s"})
    assert status in (400, 403) and r["como_corrigir"]
    assert _RmFalso.recebidos == []


def test_metodo_e_credenciais_obrigatorios(ambiente):
    _, base = ambiente
    caminho = "/rmsrestdataserver/rest/GlbUsuarioData"
    assert _chamar(base, "/rm", {"metodo": "PATCH", "caminho": caminho, "usuario": "u", "senha": "s"})[0] == 400
    assert _chamar(base, "/rm", {"metodo": "GET", "caminho": caminho})[0] == 400


def test_lote_post_continua_apos_erro_e_conta(ambiente):
    _, base = ambiente
    regs = [{"CODUSUARIO": "ana"}, {"CODUSUARIO": "ruim"}, {"CODUSUARIO": "bia"}]
    status, _, r = _chamar(base, "/rm/lote", {"metodo": "POST", "caminho": "/rmsrestdataserver/rest/GlbUsuarioData",
                                              "registros": regs, "usuario": "mestre", "senha": SENHA})
    assert status == 200
    assert (r["total"], r["sucesso"], r["falhas"], r["nao_enviados"]) == (3, 2, 1, 0)
    assert r["resultados"][1]["ok"] is False and r["resultados"][1]["status"] == 500


def test_lote_put_usa_chave_na_url_e_para_no_erro(ambiente):
    _, base = ambiente
    regs = [{"CODUSUARIO": "ana"}, {"NOME": "sem chave"}, {"CODUSUARIO": "bia"}]
    _, _, r = _chamar(base, "/rm/lote", {"metodo": "PUT", "caminho": "/rmsrestdataserver/rest/GlbUsuarioData",
                                         "campo_chave": "CODUSUARIO", "parar_no_erro": True,
                                         "registros": regs, "usuario": "mestre", "senha": SENHA})
    assert (r["enviados"], r["sucesso"], r["nao_enviados"]) == (2, 1, 1)
    assert _RmFalso.recebidos[0]["caminho"].endswith("/GlbUsuarioData/ana")


def test_cabecalhos_a_mais_vao_para_o_rm_como_no_postman(ambiente):
    # EstLOCData e FisTributoData pedem o contexto da coligada (cabeçalho CODCOLIGADA).
    _, base = ambiente
    _, _, r = _chamar(base, "/rm", {"metodo": "GET", "caminho": "/rmsrestdataserver/rest/EstLOCData",
                                    "cabecalhos": {"CODCOLIGADA": "1", "Alias": "CorporeRM"},
                                    "usuario": "mestre", "senha": SENHA})
    assert r["ok"]
    rec = _RmFalso.recebidos[-1]
    assert (rec["coligada"], rec["alias"]) == ("1", "CorporeRM")
    assert base64.b64decode(rec["auth"].split()[1]).decode() == f"mestre:{SENHA}"

    _chamar(base, "/rm/varios", {"chamadas": [{"caminho": "/rmsrestdataserver/rest/EstLOCData/1$_$1$_$01"}],
                                 "cabecalhos": {"CODCOLIGADA": "1"}, "usuario": "mestre", "senha": SENHA})
    assert _RmFalso.recebidos[-1]["coligada"] == "1"


def test_lote_manda_a_coligada_de_cada_registro_no_cabecalho(ambiente):
    _, base = ambiente
    regs = [{"CODCOLIGADA": 1, "CODFILIAL": 1, "CODLOC": "01"}, {"CODCOLIGADA": 2, "CODFILIAL": 1, "CODLOC": "01"},
            {"CODLOC": "sem coligada"}]
    _, _, r = _chamar(base, "/rm/lote", {"metodo": "POST", "caminho": "/rmsrestdataserver/rest/EstLOCData",
                                         "campo_chave": "CODCOLIGADA,CODFILIAL,CODLOC", "se_existir": "erro",
                                         "cabecalhos": {"CODCOLIGADA": "1", "Alias": "CorporeRM"}, "paralelo": 1,
                                         "registros": regs, "usuario": "mestre", "senha": SENHA})
    assert r["sucesso"] == 3
    assert [x["coligada"] for x in _RmFalso.recebidos] == ["1", "2", "1"]
    assert all(x["alias"] == "CorporeRM" for x in _RmFalso.recebidos)


@pytest.mark.parametrize("cabecalhos", [
    {"Authorization": "Basic xxx"}, {"Host": "outro"}, {"X-Conector-Token": "a"}, {"Proxy-Authorization": "x"},
    {"CODCOLIGADA": "1\r\nX-Injetado: 1"}, {"nome com espaço": "1"}, ["CODCOLIGADA", "1"],
])
def test_cabecalho_controlado_ou_invalido_e_recusado(ambiente, cabecalhos):
    _, base = ambiente
    status, _, r = _chamar(base, "/rm", {"metodo": "GET", "caminho": "/rmsrestdataserver/rest/EstLOCData",
                                         "cabecalhos": cabecalhos, "usuario": "mestre", "senha": SENHA})
    assert status == 400 and r["erro"]
    assert _RmFalso.recebidos == []


def test_senha_nunca_aparece_no_log(ambiente):
    cfg, base = ambiente
    _chamar(base, "/rm", {"metodo": "POST", "caminho": "/rmsrestdataserver/rest/GlbUsuarioData",
                          "corpo": {"CODUSUARIO": "ana"}, "usuario": "mestre", "senha": SENHA})
    texto = "\n".join(cfg.log)
    assert SENHA not in texto and "mestre" not in texto and "ana" not in texto
    assert "POST /rmsrestdataserver/rest/GlbUsuarioData -> 200" in texto


def test_rm_fora_do_ar_da_mensagem_de_como_corrigir():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        porta_livre = s.getsockname()[1]
    cfg = conector.Config(rm=f"http://127.0.0.1:{porta_livre}", token="X", timeout=3)
    with pytest.raises(conector.ErroConector) as e:
        conector.chamar_rm(cfg, "GET", "/rmsrestdataserver/rest/X", "u", "s")
    assert e.value.status == 502 and "porta" in e.value.como_corrigir


def test_normalizar_rm():
    assert conector.normalizar_rm("https://rm.cliente.com:8051/qualquer/coisa") == "https://rm.cliente.com:8051"
    with pytest.raises(ValueError):
        conector.normalizar_rm("rm.cliente.com:8051")


def test_main_recusa_endereco_invalido(capsys):
    assert conector.main(["--rm", "ftp://x"]) == 2


# --- 1.1: várias bases, chave composta, registro existente ------------------------

LOTE = "/rm/lote"
DS = "/rmsrestdataserver/rest/GlbUsuarioData"


def test_status_lista_as_bases(ambiente):
    cfg, base = ambiente
    cfg.bases = {"homolog": cfg.rm, "producao": cfg.rm}
    _, _, r = _chamar(base, "/status")
    assert [b["nome"] for b in r["bases"]] == ["homolog", "producao"] and r["versao"] == conector.VERSAO


def test_chamada_vai_para_a_base_escolhida_e_base_desconhecida_e_recusada(ambiente):
    cfg, base = ambiente
    cfg.bases = {"origem": "http://127.0.0.1:9", "destino": cfg.rm}  # origem: porta fechada
    status, _, r = _chamar(base, "/rm", {"metodo": "GET", "caminho": DS, "base": "destino",
                                         "usuario": "u", "senha": SENHA})
    assert status == 200 and r["ok"] and len(_RmFalso.recebidos) == 1
    status, _, r = _chamar(base, "/rm", {"metodo": "GET", "caminho": DS, "base": "outra",
                                         "usuario": "u", "senha": SENHA})
    assert status == 400 and "destino" in r["como_corrigir"]
    assert any("[destino] GET" in linha for linha in cfg.log)


def test_chave_composta_usa_separador_do_rm():
    reg = {"CODCOLIGADA": 1, "CODEVENTO": 7, "NOME": "x"}
    assert conector.chave_do_registro(reg, "CODCOLIGADA,CODEVENTO") == "1$_$7"
    assert conector.chave_do_registro(reg, "CODCOLIGADA, CODFALTANTE") == ""
    assert conector.chave_do_registro({"CODUSUARIO": "ana"}, "CODUSUARIO") == "ana"


def test_put_com_chave_composta(ambiente):
    _, base = ambiente
    _, _, r = _chamar(base, LOTE, {"metodo": "PUT", "caminho": "/rmsrestdataserver/rest/CtbEventoData",
                                   "campo_chave": "CODCOLIGADA,CODEVENTO", "usuario": "u", "senha": SENHA,
                                   "registros": [{"CODCOLIGADA": 1, "CODEVENTO": 1}]})
    assert r["sucesso"] == 1 and _RmFalso.recebidos[0]["caminho"].endswith("/CtbEventoData/1$_$1")


def test_post_pula_ou_altera_o_que_ja_existe(ambiente):
    _, base = ambiente
    regs = [{"CODUSUARIO": "ana"}, {"CODUSUARIO": "naoexiste"}]  # ana existe no RM falso
    pedido = {"metodo": "POST", "caminho": DS, "campo_chave": "CODUSUARIO", "usuario": "u", "senha": SENHA,
              "registros": regs}

    _, _, r = _chamar(base, LOTE, {**pedido, "se_existir": "pular"})
    assert [x["acao"] for x in r["resultados"]] == ["pulado", "incluido"] and r["pulados"] == 1
    enviados = [(x["metodo"], x["caminho"]) for x in _RmFalso.recebidos]
    # as consultas de existência rodam em paralelo: a ordem entre elas varia
    assert sorted(enviados[:2]) == [("GET", f"{DS}/ana"), ("GET", f"{DS}/naoexiste")] and enviados[2:] == [("POST", DS)]

    _RmFalso.recebidos.clear()
    _, _, r = _chamar(base, LOTE, {**pedido, "se_existir": "alterar"})
    assert [x["acao"] for x in r["resultados"]] == ["alterado", "incluido"]
    assert ("PUT", f"{DS}/ana") in [(x["metodo"], x["caminho"]) for x in _RmFalso.recebidos]


def test_se_existir_exige_campo_chave_e_valor_valido(ambiente):
    _, base = ambiente
    pedido = {"metodo": "POST", "caminho": DS, "usuario": "u", "senha": SENHA, "registros": [{"CODUSUARIO": "a"}]}
    assert _chamar(base, LOTE, {**pedido, "se_existir": "pular"})[0] == 400
    assert _chamar(base, LOTE, {**pedido, "se_existir": "x", "campo_chave": "CODUSUARIO"})[0] == 400


def test_ler_bases():
    assert conector.ler_bases(["https://rm:8051/x"]) == {"principal": "https://rm:8051"}
    assert conector.ler_bases(["homolog=https://a:1", "producao=http://b:2"]) == {
        "homolog": "https://a:1", "producao": "http://b:2"}
    with pytest.raises(ValueError):
        conector.ler_bases(["a=https://x:1", "a=https://y:1"])
    with pytest.raises(ValueError):
        conector.ler_bases(["nome ruim=https://x:1"])


# --- 1.2: dois cliques, código fixo -------------------------------------------------

def test_codigo_de_pareamento_fica_guardado(tmp_path):
    arq = tmp_path / "cfg.json"
    c1 = conector.codigo_de_pareamento(arquivo=arq)
    assert len(c1) == 8 and conector.codigo_de_pareamento(arquivo=arq) == c1  # não muda ao reabrir
    c2 = conector.codigo_de_pareamento(novo=True, arquivo=arq)
    assert c2 != c1 and conector.codigo_de_pareamento(arquivo=arq) == c2
    assert "senha" not in arq.read_text(encoding="utf-8").lower()


def test_dois_cliques_sem_rm_local_abre_sem_perguntar_nada(tmp_path, monkeypatch):
    arq = tmp_path / "cfg.json"
    monkeypatch.setattr("builtins.input", lambda _: pytest.fail("não deveria perguntar nada"))
    monkeypatch.setattr(conector, "detectar_rm_local", lambda raizes=None: [])  # máquina sem RM
    assert conector.perguntar_argumentos(arq) == []  # bases do cliente entram pela tela


def test_dois_cliques_reaproveita_as_bases_guardadas(tmp_path, monkeypatch):
    arq = tmp_path / "cfg.json"
    conector.salvar_config({"bases": ["cliente-hml=https://rm-hml:8051"]}, arq)
    monkeypatch.setattr("builtins.input", lambda _: pytest.fail("não deveria perguntar nada"))
    assert conector.perguntar_argumentos(arq) == ["--rm", "cliente-hml=https://rm-hml:8051"]


def test_dois_cliques_com_erro_segura_a_janela(monkeypatch):
    perguntas = []
    monkeypatch.setattr(conector.sys, "argv", ["conector_rm.py"])
    monkeypatch.setattr(conector, "perguntar_argumentos", lambda **_: ["--rm", "ftp://x"])
    monkeypatch.setattr("builtins.input", lambda texto: perguntas.append(texto) or "")
    monkeypatch.delenv("CONECTOR_SEM_PAUSA", raising=False)
    assert conector.iniciar() == 2
    assert perguntas and "Enter" in perguntas[0]


def test_site_nao_autorizado_e_avisado_na_janela(ambiente):
    cfg, base = ambiente
    status, _, _ = _chamar(base, "/status", origem="https://outro-site.vercel.app")
    assert status == 403
    _chamar(base, "/status", origem="https://outro-site.vercel.app")
    avisos = [l for l in cfg.log if "RECUSADO" in l]
    assert len(avisos) == 1  # uma vez por site, sem encher a janela
    assert "https://outro-site.vercel.app" in avisos[0] and ORIGEM in avisos[0]


# --- 1.3: endereços de deploy da Vercel e /ping ---------------------------------------

def test_origem_com_curinga_para_deploys_da_vercel():
    lista = ("https://acelerador-rm.vercel.app", "https://acelerador-*-mateusroliveira-collab.vercel.app")
    ok = conector.origem_autorizada
    assert ok("https://acelerador-m2sap88pd-mateusroliveira-collab.vercel.app", lista)
    assert ok("https://acelerador-git-melhorias-mateusroliveira-collab.vercel.app", lista)
    assert ok("https://acelerador-rm.vercel.app/", lista)
    assert not ok("https://acelerador-x.evil.com/-mateusroliveira-collab.vercel.app", lista)
    assert not ok("https://acelerador-x.mateusroliveira-collab.vercel.app", lista)  # * não atravessa "."
    assert not ok("https://acelerador-abc-outra-equipe.vercel.app", lista)
    assert not ok("http://acelerador-abc-mateusroliveira-collab.vercel.app", lista)
    assert not ok(None, lista)


def test_ping_diz_se_o_site_e_aceito_sem_revelar_nada(ambiente):
    _, base = ambiente
    status, cab, r = _chamar(base, "/ping", token=None, origem="https://outro-site.vercel.app")
    assert status == 200 and r == {"conector": True, "versao": conector.VERSAO, "origem_autorizada": False}
    assert cab.get("Access-Control-Allow-Origin") == "https://outro-site.vercel.app"
    _, _, r = _chamar(base, "/ping", token=None)
    assert r["origem_autorizada"] is True


def test_origens_do_site_inclui_padrao_dos_deploys():
    assert conector.origens_do_site("https://acelerador-m2sap88pd-mateusroliveira-collab.vercel.app/") == [
        "https://acelerador-m2sap88pd-mateusroliveira-collab.vercel.app",
        "https://acelerador-*-mateusroliveira-collab.vercel.app",
        conector.SITE_PADRAO,
    ]
    assert conector.origens_do_site(conector.SITE_PADRAO) == [conector.SITE_PADRAO]
    assert conector.origens_do_site("http://localhost:3000") == ["http://localhost:3000", conector.SITE_PADRAO]


# --- 1.3.1: endereço colado com o caminho da página ------------------------------------

def test_endereco_com_caminho_vira_so_a_origem():
    assert conector.so_origem("https://Acelerador-13elcv5dx-x.vercel.app/gerador-dataserver?a=1") == \
        "https://acelerador-13elcv5dx-x.vercel.app"
    assert conector.so_origem("acelerador-rm.vercel.app/hub-mit41") == "https://acelerador-rm.vercel.app"
    assert conector.so_origem("http://localhost:3000/") == "http://localhost:3000"


def test_origem_salva_com_caminho_passa_a_funcionar():
    # exatamente o que estava salvo na máquina do analista (config do 1.2)
    origens = conector.origens_autorizadas([
        "https://acelerador-13elcv5dx-mateusroliveira-collab.vercel.app/gerador-dataserver",
        "https://acelerador-rm.vercel.app",
    ])
    assert origens == (
        "https://acelerador-13elcv5dx-mateusroliveira-collab.vercel.app",
        "https://acelerador-*-mateusroliveira-collab.vercel.app",
        "https://acelerador-rm.vercel.app",
    )
    assert conector.origem_autorizada("https://acelerador-m2sap88pd-mateusroliveira-collab.vercel.app", origens)


# --- 1.4: RM instalado nesta máquina ----------------------------------------------------

def _rm_instalado(raiz, nome, porta_http, alias, instalacao="CorporeRM"):
    pasta = raiz / instalacao / "RM.Net"
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / f"{nome}.exe.config").write_text(
        '<configuration><appSettings>'
        f'<add key="DefaultDB" value="{alias}" /><add key="Port" value="8050" />'
        f'<add key="HTTPPort" value="{porta_http}" />'
        '<add key="ConnectionString" value="Password=NAO-PODE-APARECER" />'
        '</appSettings></configuration>', encoding="utf-8")


def test_detecta_rm_local_porta_alias_e_se_esta_no_ar(tmp_path):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        s.listen()
        porta_no_ar = s.getsockname()[1]
        _rm_instalado(tmp_path, "RM.Host.Service1", 59999, "OutroBanco")
        _rm_instalado(tmp_path, "RM.Host.Service", porta_no_ar, "CorporeRM")
        _rm_instalado(tmp_path, "RM.Host.Service", 59998, "", instalacao="Base-FIEPE")
        achados = conector.detectar_rm_local([tmp_path])
    # por instalação (pasta), e o serviço principal primeiro em cada uma
    assert [(a["instalacao"], a["servico"]) for a in achados] == [
        ("Base-FIEPE", "RM.Host.Service"), ("CorporeRM", "RM.Host.Service"), ("CorporeRM", "RM.Host.Service1")]
    assert achados[1] == {"instalacao": "CorporeRM", "servico": "RM.Host.Service",
                          "endereco": f"http://localhost:{porta_no_ar}", "porta": porta_no_ar,
                          "alias": "CorporeRM", "no_ar": True}
    assert achados[2]["no_ar"] is False
    assert "NAO-PODE-APARECER" not in json.dumps(achados)
    assert conector.alias_da_base(f"http://localhost:{porta_no_ar}", achados) == "CorporeRM"
    assert conector.alias_da_base(f"http://rm.cliente.com:{porta_no_ar}", achados) is None
    assert conector.detectar_rm_local([tmp_path / "nao-existe"]) == []


def test_dois_cliques_sugere_o_rm_desta_maquina(tmp_path, monkeypatch):
    arq = tmp_path / "cfg.json"
    monkeypatch.setattr(conector, "detectar_rm_local", lambda raizes=None: [
        {"instalacao": "Base-FIEPE", "servico": "RM.Host.Service", "endereco": "http://localhost:8061",
         "porta": 8061, "alias": None, "no_ar": True},
        {"instalacao": "CorporeRM", "servico": "RM.Host.Service", "endereco": "http://localhost:8051",
         "porta": 8051, "alias": "CorporeRM", "no_ar": True},
        {"instalacao": "CorporeRM", "servico": "RM.Host.Service1", "endereco": "http://localhost:8053",
         "porta": 8053, "alias": "CorporeRM", "no_ar": True},  # mesma instalação: não vira outra base
    ])
    monkeypatch.setattr("builtins.input", lambda _: "")  # Enter em tudo
    argv = conector.perguntar_argumentos(arq)
    assert argv == ["--rm", "base-fiepe=http://localhost:8061", "--rm", "corporerm=http://localhost:8051"]
    assert conector.ler_bases([argv[1], argv[3]]) == {"base-fiepe": "http://localhost:8061",
                                                     "corporerm": "http://localhost:8051"}


def test_status_mostra_alias_da_base_local(ambiente, monkeypatch):
    cfg, base = ambiente
    cfg.detectar_local = True
    porta = int(cfg.rm.rsplit(":", 1)[1])
    cfg.bases = {"local": f"http://localhost:{porta}"}
    monkeypatch.setattr(conector, "detectar_rm_local", lambda raizes=None: [
        {"instalacao": "CorporeRM", "servico": "RM.Host.Service", "endereco": f"http://localhost:{porta}",
         "porta": porta, "alias": "CorporeRM", "no_ar": True}])
    _, _, r = _chamar(base, "/status")
    assert [{k: b[k] for k in ("nome", "rm", "alias")} for b in r["bases"]] == [
        {"nome": "local", "rm": f"http://localhost:{porta}", "alias": "CorporeRM"}]
    assert r["bases"][0]["teste"]["responde"] is True
    assert r["rm_local"][0]["alias"] == "CorporeRM" and "porta" not in r["rm_local"][0]


def test_atalho_sem_bases_detecta_o_rm_e_usa_o_site_do_atalho(tmp_path, monkeypatch):
    chamado = {}
    monkeypatch.setattr(conector, "ARQUIVO_CONFIG", tmp_path / "cfg.json")
    monkeypatch.setattr(conector, "detectar_rm_local", lambda raizes=None: [
        {"instalacao": "CorporeRM", "servico": "RM.Host.Service", "endereco": "http://localhost:8051",
         "porta": 8051, "alias": "CorporeRM", "no_ar": True}])
    perguntas = []
    monkeypatch.setattr("builtins.input", lambda texto: perguntas.append(texto) or "")
    monkeypatch.setattr(conector, "main", lambda argv: chamado.setdefault("argv", argv) and 0)
    site = "https://acelerador-m2sap88pd-mateusroliveira-collab.vercel.app"
    assert conector.iniciar(["--origem", site, "--porta", "8765"]) == 0
    argv = chamado["argv"]
    assert argv[:2] == ["--rm", "corporerm=http://localhost:8051"]
    assert site in argv and "https://acelerador-*-mateusroliveira-collab.vercel.app" in argv
    assert argv[-2:] == ["--porta", "8765"]
    assert not any("site" in p.lower() for p in perguntas)  # o site veio do atalho: não pergunta


# --- 2.0: o conector serve o Acelerador, bases pela tela, teste da base --------------

class _SiteFalso(BaseHTTPRequestHandler):
    recebidos: list = []

    def log_message(self, *a):
        pass

    def _tratar(self):
        tamanho = int(self.headers.get("Content-Length") or 0)
        corpo = self.rfile.read(tamanho) if tamanho else b""
        _SiteFalso.recebidos.append({"metodo": self.command, "caminho": self.path, "corpo": corpo,
                                     "rsc": self.headers.get("RSC"), "cookie": self.headers.get("Cookie")})
        if self.path == "/conector-rm":
            self.send_response(307)
            self.send_header("Location", f"http://{self.headers['Host']}/evento-contabil-automatico")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        dados = (b"<html>Acelerador</html>" if self.path == "/" else
                 json.dumps({"caminho": self.path, "recebi": corpo.decode()}).encode())
        self.send_response(200 if self.path != "/nao-existe" else 404)
        self.send_header("Content-Type", "text/html" if self.path == "/" else "application/json")
        self.send_header("Set-Cookie", "rastreio=1")
        self.send_header("Content-Length", str(len(dados)))
        self.end_headers()
        self.wfile.write(dados)

    do_GET = do_POST = _tratar


@pytest.fixture()
def com_site(ambiente):
    cfg, base = ambiente
    _SiteFalso.recebidos = []
    site = _subir(ThreadingHTTPServer(("127.0.0.1", 0), _SiteFalso))
    cfg.site = f"http://127.0.0.1:{site.server_address[1]}"
    yield cfg, base
    site.shutdown()


def _get(base, caminho, cabecalhos=None):
    req = urllib.request.Request(base + caminho, headers=cabecalhos or {})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, dict(r.headers), r.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read()


def test_conector_serve_as_paginas_do_site(com_site):
    _, base = com_site
    status, cab, corpo = _get(base, "/", {"RSC": "1"})
    assert status == 200 and corpo == b"<html>Acelerador</html>" and cab["Content-Type"] == "text/html"
    assert "Set-Cookie" not in cab  # só cabeçalhos da lista
    assert _SiteFalso.recebidos[-1]["rsc"] == "1"  # cabeçalho do Next repassado
    assert _get(base, "/nao-existe")[0] == 404


def test_post_da_tela_vai_para_a_api_do_site(com_site):
    _, base = com_site
    req = urllib.request.Request(base + "/api/v1/dataserver/glb-usuario/lote", data=b'{"x": 1}', method="POST",
                                 headers={"Content-Type": "application/json", "Origin": base})
    with urllib.request.urlopen(req, timeout=10) as r:
        assert json.loads(r.read()) == {"caminho": "/api/v1/dataserver/glb-usuario/lote", "recebi": '{"x": 1}'}


def test_redirecionamento_do_site_fica_no_conector(com_site):
    _, base = com_site
    req = urllib.request.Request(base + "/conector-rm")
    abridor = urllib.request.build_opener(type("SemSeguir", (urllib.request.HTTPRedirectHandler,),
                                               {"redirect_request": lambda *a, **k: None}))
    try:
        abridor.open(req, timeout=10)
        pytest.fail("esperava 307")
    except urllib.error.HTTPError as e:
        assert e.code == 307 and e.headers["Location"] == "/evento-contabil-automatico"


def test_nome_de_host_estranho_e_barrado(com_site):
    _, base = com_site
    porta = base.rsplit(":", 1)[1]
    assert _get(base, "/", {"Host": f"site-malicioso.com:{porta}"})[0] == 403
    assert _get(base, "/status", {"Host": f"site-malicioso.com:{porta}", "X-Conector-Token": "ABCD1234"})[0] == 403
    assert _get(base, "/", {"Host": f"localhost:{porta}"})[0] == 200


def test_codigo_so_para_a_pagina_do_proprio_conector(com_site):
    _, base = com_site
    status, _, corpo = _get(base, "/conector/pareamento", {"Sec-Fetch-Site": "same-origin"})
    assert status == 200 and json.loads(corpo)["token"] == "ABCD1234"
    assert _get(base, "/conector/pareamento", {"Origin": base})[0] == 200
    assert _get(base, "/conector/pareamento", {"Sec-Fetch-Site": "cross-site"})[0] == 403
    assert _get(base, "/conector/pareamento", {"Origin": "https://acelerador-rm.vercel.app"})[0] == 403
    assert _get(base, "/conector/pareamento")[0] == 403  # sem sinal de mesma origem


def test_pagina_do_conector_pode_chamar_a_api_do_conector(com_site):
    _, base = com_site
    status, _, r = _chamar(base, "/status", origem=base)  # Origin = o próprio conector
    assert status == 200 and r["serve_site"] is True


def test_adicionar_testar_e_remover_base_pela_tela(ambiente, tmp_path):
    cfg, base = ambiente
    cfg.arquivo_config = tmp_path / "cfg.json"
    cfg.bases, cfg.rm = {}, ""
    porta_rm = _RmFalso_porta(cfg)
    status, _, r = _chamar(base, "/conector/bases", {"nome": "Cliente-HML", "endereco": f"http://127.0.0.1:{porta_rm}/qualquer"})
    assert status == 200 and r["base"]["nome"] == "cliente-hml" and r["base"]["teste"]["rest"] is True
    assert conector.ler_config(cfg.arquivo_config)["bases"] == [f"cliente-hml=http://127.0.0.1:{porta_rm}"]
    _, _, st = _chamar(base, "/status")
    assert [b["nome"] for b in st["bases"]] == ["cliente-hml"]
    # repetida, endereço inválido, RM fora do ar
    assert _chamar(base, "/conector/bases", {"nome": "cliente-hml", "endereco": f"http://127.0.0.1:{porta_rm}"})[0] == 400
    assert _chamar(base, "/conector/bases", {"nome": "x", "endereco": "ftp://nada"})[0] == 400
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        livre = s.getsockname()[1]
    status, _, r = _chamar(base, "/conector/bases", {"nome": "fora", "endereco": f"http://127.0.0.1:{livre}"})
    assert status == 400 and "não respondeu" in r["erro"] and r["como_corrigir"]
    # remover
    assert _chamar(base, "/conector/bases/remover", {"nome": "cliente-hml"})[0] == 200
    assert conector.ler_config(cfg.arquivo_config)["bases"] == []
    status, _, r = _chamar(base, "/rm", {"metodo": "GET", "caminho": "/rmsrestdataserver/rest/X", "usuario": "u", "senha": "s"})
    assert status == 400 and "Nenhuma base" in r["erro"]


def _RmFalso_porta(cfg):
    return _porta_rm_falso[0]


def test_adicionar_base_exige_codigo(ambiente):
    _, base = ambiente
    assert _chamar(base, "/conector/bases", {"nome": "x", "endereco": "http://127.0.0.1:1"}, token="ERRADO")[0] == 401


def test_testar_base_interpreta_respostas_do_rm(ambiente):
    cfg, _ = ambiente
    r = conector.testar_base(cfg, cfg.rm, usar_cache=False)
    assert r["responde"] and r["rest"] and r["http"] == 200
    assert _RmFalso.recebidos[-1]["auth"] is None  # nunca manda credencial no teste
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        livre = s.getsockname()[1]
    r = conector.testar_base(cfg, f"http://127.0.0.1:{livre}", usar_cache=False)
    assert not r["responde"] and r["como_corrigir"]


def test_main_sem_bases_e_aceito_e_bases_guardadas_entram(tmp_path, monkeypatch):
    arq = tmp_path / "cfg.json"
    conector.salvar_config({"bases": ["guardada=https://rm-cliente:8051"]}, arq)
    criado = {}

    def fake_servidor(cfg, porta):
        criado["cfg"] = cfg
        raise OSError("porta ocupada (para o teste parar aqui)")

    monkeypatch.setattr(conector, "criar_servidor", fake_servidor)
    assert conector.main(["--rm", "local=http://localhost:8051", "--sem-navegador"], arq) == 2
    assert criado["cfg"].lista_bases() == {"local": "http://localhost:8051", "guardada": "https://rm-cliente:8051"}
    assert criado["cfg"].site == conector.SITE_PADRAO
    assert conector.main(["--sem-navegador", "--site", ""], arq) == 2  # sem --rm também abre


def test_senha_vai_so_na_inclusao_nunca_no_put(ambiente):
    _, base = ambiente
    regs = [{"CODUSUARIO": "ana", "SENHA": "inicial"}, {"CODUSUARIO": "naoexiste", "SENHA": "inicial"}]
    pedido = {"metodo": "POST", "caminho": DS, "campo_chave": "CODUSUARIO", "usuario": "u", "senha": SENHA,
              "registros": regs, "se_existir": "alterar", "campos_so_inclusao": ["SENHA"]}
    _, _, r = _chamar(base, LOTE, pedido)
    assert [x["acao"] for x in r["resultados"]] == ["alterado", "incluido"]
    enviados = {(x["metodo"], x["caminho"]): x["corpo"] for x in _RmFalso.recebidos if x["metodo"] != "GET"}
    assert "SENHA" not in enviados[("PUT", f"{DS}/ana")]  # ana já existia: alterada SEM trocar a senha
    assert enviados[("POST", DS)]["SENHA"] == "inicial"  # usuário novo: vai com a senha

    _RmFalso.recebidos.clear()
    _chamar(base, LOTE, {**pedido, "metodo": "PUT", "se_existir": None})
    assert all("SENHA" not in x["corpo"] for x in _RmFalso.recebidos)


# --- 2.1: desempenho e robustez -------------------------------------------------------

def test_lote_em_paralelo_e_mais_rapido_e_mantem_a_ordem(ambiente):
    cfg, base = ambiente
    regs = [{"CODUSUARIO": f"u{i}", "NOME": "lento"} for i in range(8)]
    pedido = {"metodo": "POST", "caminho": DS, "usuario": "u", "senha": SENHA, "registros": regs}
    t = time.monotonic()
    _, _, um = _chamar(base, LOTE, {**pedido, "paralelo": 1})
    sequencial = time.monotonic() - t
    t = time.monotonic()
    _, _, quatro = _chamar(base, LOTE, {**pedido, "paralelo": 4})
    paralelo = time.monotonic() - t
    assert um["sucesso"] == quatro["sucesso"] == 8
    assert [r["indice"] for r in quatro["resultados"]] == list(range(1, 9))  # ordem preservada
    assert paralelo < sequencial / 2  # 8 x 0,3 s em sequência vs. 4 ao mesmo tempo


def test_parar_no_erro_continua_um_por_vez(ambiente):
    _, base = ambiente
    regs = [{"CODUSUARIO": "a"}, {"CODUSUARIO": "ruim"}, {"CODUSUARIO": "c"}, {"CODUSUARIO": "d"}]
    _, _, r = _chamar(base, LOTE, {"metodo": "POST", "caminho": DS, "usuario": "u", "senha": SENHA,
                                   "registros": regs, "parar_no_erro": True, "paralelo": 8})
    assert (r["enviados"], r["nao_enviados"]) == (2, 2)


def test_consulta_tenta_de_novo_quando_o_rm_esta_ocupado(ambiente):
    _, base = ambiente
    _, _, r = _chamar(base, "/rm", {"metodo": "GET", "caminho": "/rmsrestdataserver/rest/instavel",
                                    "usuario": "u", "senha": SENHA})
    assert r["ok"] and r["status"] == 200 and _RmFalso.instavel == 2


def test_inclusao_nao_e_repetida(ambiente):
    _, base = ambiente
    _, _, r = _chamar(base, "/rm", {"metodo": "POST", "caminho": "/rmsrestdataserver/rest/instavel",
                                    "corpo": {"x": 1}, "usuario": "u", "senha": SENHA})
    assert r["status"] == 503 and _RmFalso.instavel == 1  # POST não é repetido (evita duplicar)


def test_http_200_com_erro_do_rm_nao_conta_como_sucesso(ambiente):
    _, base = ambiente
    _, _, r = _chamar(base, "/rm", {"metodo": "GET", "caminho": "/rmsrestdataserver/rest/erro-negocio",
                                    "usuario": "u", "senha": SENHA})
    assert r["status"] == 200 and r["ok"] is False


def test_varias_consultas_ao_mesmo_tempo(ambiente):
    _, base = ambiente
    chamadas = [{"caminho": f"/rmsrestdataserver/rest/CtbEvento/1$_${i}"} for i in range(1, 6)] + \
               [{"caminho": "/rmsrestdataserver/rest/X/naoexiste"}, {"caminho": "//fora"}]
    status, _, r = _chamar(base, "/rm/varios", {"chamadas": chamadas, "usuario": "u", "senha": SENHA})
    assert status == 200 and r["total"] == 7 and r["sucesso"] == 5
    assert [x["indice"] for x in r["resultados"]] == list(range(1, 8))
    assert r["resultados"][5]["status"] == 404 and "erro" in r["resultados"][6]
    assert _chamar(base, "/rm/varios", {"chamadas": [], "usuario": "u", "senha": SENHA})[0] == 400


def test_conexao_com_o_rm_e_reaproveitada():
    """Servidor HTTP/1.1 que mantém a conexão: várias chamadas, uma conexão só."""
    conexoes = set()

    class RmKeepAlive(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *a):
            pass

        def do_GET(self):
            conexoes.add(self.client_address)
            dados = b'{"data": []}'
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(dados)))
            self.end_headers()
            self.wfile.write(dados)

    rm = _subir(ThreadingHTTPServer(("127.0.0.1", 0), RmKeepAlive))
    try:
        cfg = conector.Config(rm=f"http://127.0.0.1:{rm.server_address[1]}", token="X", timeout=5,
                              detectar_local=False)
        for _ in range(5):
            assert conector.chamar_rm(cfg, "GET", "/rmsrestdataserver/rest/X", "u", "s")["ok"]
        assert len(conexoes) == 1
    finally:
        rm.shutdown()


def test_versao_do_conector_e_a_que_o_site_espera():
    # A tela avisa "conector desatualizado" comparando com VERSAO_ATUAL (app/lib/conector.ts).
    ts = (_ARQ.parent.parent.parent / "app" / "lib" / "conector.ts").read_text(encoding="utf-8")
    assert f'export const VERSAO_ATUAL = "{conector.VERSAO}";' in ts


def test_resposta_grande_chega_inteira(ambiente):
    _, base = ambiente
    _, _, r = _chamar(base, "/rm", {"metodo": "GET", "caminho": "/rmsrestdataserver/rest/FisTributoData/grande",
                                    "usuario": "mestre", "senha": SENHA})
    assert r["ok"] and r["truncado"] is False
    assert len(r["corpo"]["data"]) == 10_000
