"use client";

import { useDeferredValue, useEffect, useMemo, useRef, useState } from "react";
import {
  ENDERECO_LOCAL,
  PORTA_PADRAO,
  VERSAO_ATUAL,
  StatusConector,
  atalhoWindows,
  comandoConector,
  detectarConectorLocal,
  lerConexaoSalva,
  mensagemConectorInacessivel,
  pingConector,
  salvarConexao,
  urlConector,
  versaoAtende,
} from "../lib/conector";
import { baixarBlob } from "../lib/download";
import {
  Registro,
  chaveDoRegistro,
  chaveNaUrl,
  camposComTipoMisto,
  camposComValorInvalido,
  camposQueFaltaram,
  chaveNaoBateComId,
  converterParaNumero,
  daColigada,
  definirCampo,
  descobrirCampoChave,
  descricaoDoRegistro,
  extrairRegistros,
  lerArquivoJson,
  lerRegistros,
  limparParaEnvio,
  mensagemDoRm,
  preencherOndeFalta,
  repetidosPelaChave,
  textoEnvelope,
  trocarColigada,
  valoresDoCampo,
} from "../lib/registros";
import { AjustesCorpo } from "./AjustesCorpo";
import { Aviso, BarraProgresso, Secao, Selo, estilo } from "./ui";

/**
 * "Postman facilitado" para o REST DataServer do RM, pelo conector local.
 *
 * 1. Conexão: conecta sozinho quando a página é aberta pelo conector
 *    (http://127.0.0.1:8765); bases do RM adicionadas e testadas aqui.
 * 2. Requisição: GET/POST/PUT/DELETE; o corpo aceita o JSON no formato do GET
 *    ({"messages","length","data"}), uma lista ou um registro, e vários arquivos .json
 *    de uma vez (escolhidos ou arrastados). "Ajustar os registros" deixa o JSON no ponto
 *    para a base de destino (tirar campos, valor igual em todos, filtrar, repetidos).
 * 3. Resultado: progresso por pacotes (o conector manda alguns ao mesmo
 *    tempo), resposta do RM explicada, e o que deu certo sai da seleção.
 *
 * Usuário e senha ficam só na memória do componente (o usuário pode ser
 * lembrado por base; a senha nunca).
 */

type Metodo = "GET" | "POST" | "PUT" | "DELETE";
type SeExistir = "erro" | "pular" | "alterar";

type RespostaRm = {
  ok: boolean;
  status?: number;
  tempo_ms?: number;
  corpo?: unknown;
  truncado?: boolean;
  dica?: string | null;
  erro?: string;
  como_corrigir?: string;
};

type ItemLote = {
  indice: number; // posição no corpo (1 = primeiro registro)
  chave: string | null;
  ok: boolean;
  status: number | null;
  acao?: "incluido" | "alterado" | "pulado" | null;
  resposta?: unknown;
  dica?: string | null;
  erro?: string;
  como_corrigir?: string;
};

type ResultadoLote = {
  total: number;
  sucesso: number;
  falhas: number;
  pulados: number;
  itens: ItemLote[];
  segundos: number;
  interrompido: boolean;
  campoChave: string; // o que foi usado na consulta "já existe?"
  seExistir: SeExistir | null;
};

type Progresso = { feitos: number; total: number; rotulo: string };

const PREFIXO_DS = "/rmsrestdataserver/rest/";
const TAMANHO_PACOTE = 25; // registros por chamada ao conector (mostra o progresso e permite parar)
const PARALELO = 4; // o conector manda até 4 ao RM ao mesmo tempo
const MAX_GET_COMPLETO = 300;
const MAX_PREVIA = 200_000; // caracteres da resposta mostrados na tela (o resto continua disponível)
const CHAVE_USUARIOS = "rm_usuarios_por_base"; // só o usuário, nunca a senha

const ACAO: Record<string, string> = { incluido: "incluído", alterado: "alterado", pulado: "pulado (já existe)" };

const COR_METODO: Record<Metodo, string> = {
  GET: "text-emerald-700 dark:text-emerald-300",
  POST: "text-amber-700 dark:text-amber-300",
  PUT: "text-sky-700 dark:text-sky-300",
  DELETE: "text-red-700 dark:text-red-300",
};

function parsearParametros(texto: string): Record<string, string> {
  const saida: Record<string, string> = {};
  for (const linha of texto.split("\n")) {
    const i = linha.indexOf("=");
    if (i > 0) saida[linha.slice(0, i).trim()] = linha.slice(i + 1).trim();
  }
  return saida;
}

/**
 * Cabeçalhos a mais para o RM, um por linha ("CODCOLIGADA: 1" ou "CODCOLIGADA=1"), como no
 * Postman. Linha vazia ou começando com # é ignorada.
 */
export function parsearCabecalhos(texto: string): Record<string, string> {
  const saida: Record<string, string> = {};
  for (const linha of texto.split("\n")) {
    const t = linha.trim();
    if (!t || t.startsWith("#")) continue;
    const i = t.search(/[:=]/);
    if (i > 0) saida[t.slice(0, i).trim()] = t.slice(i + 1).trim();
  }
  return saida;
}

function textoResposta(corpo: unknown) {
  return typeof corpo === "string" ? corpo : JSON.stringify(corpo, null, 2);
}

/**
 * Tira o campo de senha de uma resposta do RM (em qualquer nível). O RM devolve a senha
 * CRIPTOGRAFADA num GET por chave ou na resposta do POST: mostrar não serve, e reenviar esse
 * valor gravaria o texto criptografado como se fosse a senha.
 */
function semCampoSenha(valor: unknown, campo: string | undefined): unknown {
  if (!campo) return valor;
  if (Array.isArray(valor)) return valor.map((v) => semCampoSenha(v, campo));
  if (!valor || typeof valor !== "object") return valor;
  const saida: Record<string, unknown> = {};
  for (const [k, v] of Object.entries(valor as Record<string, unknown>)) {
    if (k === campo) continue;
    saida[k] = semCampoSenha(v, campo);
  }
  return saida;
}

function lerUsuariosSalvos(): Record<string, string> {
  try {
    return JSON.parse(localStorage.getItem(CHAVE_USUARIOS) || "{}") || {};
  } catch {
    return {};
  }
}

function lembrarUsuario(rm: string, usuario: string) {
  try {
    localStorage.setItem(CHAVE_USUARIOS, JSON.stringify({ ...lerUsuariosSalvos(), [rm]: usuario }));
  } catch {
    /* sem armazenamento: só não lembra */
  }
}

export type PostmanRmProps = {
  /** Nome do DataServer (ex.: GlbUsuarioData). Vazio = o analista informa. */
  dataserverPadrao: string;
  /** Campo(s) chave, separados por vírgula (ex.: "CODUSUARIO" ou "CODCOLIGADA,CODEVENTO"). */
  campoChavePadrao: string;
  /** Campos que nunca vão no envio (credenciais, campos controlados pelo RM). */
  camposNaoEnviar?: string[];
  /** Registros para já vir no corpo (ex.: o lote validado). */
  registrosIniciais?: Registro[];
  metodoInicial?: Metodo;
  /** Mostra "Trocar coligada" (útil para copiar entre bases/coligadas). */
  permitirTrocarColigada?: boolean;
  /** Lembra DataServer e campo chave neste navegador (chave do localStorage). */
  lembrarComo?: string;
  /** Trava o DataServer (o caminho ainda pode ser editado à mão). */
  dataserverFixo?: boolean;
  nomeArquivo?: string;
  /** Campo de senha (ex.: SENHA): vai só em inclusão, nunca num PUT; "Senha inicial" preenche quem vier sem. */
  campoSenha?: string;
  /** Valores que a inclusão (POST) exige e o registro pode não trazer; nunca vão num PUT. */
  padroesInclusao?: Record<string, unknown>;
  /** Numera as etapas 1-2-3 (desligue quando a página já numera os próprios passos). */
  numerar?: boolean;
  /**
   * Botão no resultado do GET para guardar os registros direto numa biblioteca do site.
   * "guardar" devolve o texto a mostrar (ex.: "12 novos, 3 já estavam lá").
   */
  guardarResposta?: { rotulo: string; guardar: (registros: Registro[], origem: string) => Promise<string> };
  /**
   * Cabeçalhos a mais para o RM, um por linha (ex.: "CODCOLIGADA: 1"). DataServers por coligada
   * (EstLOCData, FisTributoData...) pedem o contexto da coligada nesse cabeçalho.
   */
  cabecalhosPadrao?: string;
  /**
   * Coligada do filtro (ex.: "1"): vai no cabeçalho CODCOLIGADA (contexto do RM) e o resultado
   * do GET fica só com os registros dela. Vazio = sem filtro. Lembrado por tela.
   */
  coligadaPadrao?: string;
};

export function PostmanRm({
  dataserverPadrao,
  campoChavePadrao,
  camposNaoEnviar = [],
  registrosIniciais,
  metodoInicial = "GET",
  permitirTrocarColigada = false,
  lembrarComo,
  dataserverFixo = false,
  nomeArquivo = "registros",
  campoSenha,
  padroesInclusao,
  numerar = true,
  guardarResposta,
  cabecalhosPadrao = "",
  coligadaPadrao = "",
}: PostmanRmProps) {
  // Conexão
  const [porta, setPorta] = useState(PORTA_PADRAO);
  const [token, setToken] = useState("");
  const [status, setStatus] = useState<StatusConector | null>(null);
  const [conectando, setConectando] = useState(false);
  const [avisoConexao, setAvisoConexao] = useState<string | null>(null);
  const [modoLocal, setModoLocal] = useState(false); // página aberta pelo próprio conector (2.0+)
  const [novaBaseNome, setNovaBaseNome] = useState("");
  const [novaBaseEndereco, setNovaBaseEndereco] = useState("");
  const [salvandoBase, setSalvandoBase] = useState(false);
  const [comoAbrir, setComoAbrir] = useState(false);
  const [basesTexto, setBasesTexto] = useState("");
  const [autoassinado, setAutoassinado] = useState(false);
  const [origem, setOrigem] = useState("");
  const [usuario, setUsuario] = useState("");
  const [senha, setSenha] = useState("");
  const [baseConsulta, setBaseConsulta] = useState("");
  const [baseEnvio, setBaseEnvio] = useState("");
  // Base do "Testar login": escolhida ao lado do botão (não depende do método da requisição).
  const [baseLogin, setBaseLogin] = useState("");
  const [testeLogin, setTesteLogin] = useState<{ tipo: "ok" | "erro" | "atencao"; texto: string } | null>(null);
  const [testandoLogin, setTestandoLogin] = useState(false);

  // Requisição
  const [metodo, setMetodo] = useState<Metodo>(metodoInicial);
  const [dataserver, setDataserver] = useState(dataserverPadrao);
  const [campoChave, setCampoChave] = useState(campoChavePadrao);
  const [chave, setChave] = useState("");
  const [parametros, setParametros] = useState("");
  const [caminhoManual, setCaminhoManual] = useState<string | null>(null);
  const [corpo, setCorpo] = useState("");
  const [aba, setAba] = useState<"corpo" | "parametros" | "cabecalhos" | "opcoes">(metodoInicial === "GET" ? "parametros" : "corpo");
  const [cabecalhosTexto, setCabecalhosTexto] = useState(cabecalhosPadrao);
  const [coligada, setColigada] = useState(coligadaPadrao);
  const [filtrados, setFiltrados] = useState<{ total: number; ficaram: number } | null>(null);
  const [selecionados, setSelecionados] = useState<Set<number>>(new Set());

  // Opções de envio
  const [seExistir, setSeExistir] = useState<SeExistir>("pular");
  const [removerNulos, setRemoverNulos] = useState(true);
  const [manterId, setManterId] = useState(false);
  const [senhaInicial, setSenhaInicial] = useState(""); // só na memória desta aba
  const [pararNoErro, setPararNoErro] = useState(false);
  const [trazerCompleto, setTrazerCompleto] = useState(false);
  const [coligadaNova, setColigadaNova] = useState("");
  const [tambemContas, setTambemContas] = useState(true);

  // Resultado
  const [progresso, setProgresso] = useState<Progresso | null>(null);
  const [resposta, setResposta] = useState<RespostaRm | null>(null);
  const [lote, setLote] = useState<ResultadoLote | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [copiado, setCopiado] = useState<string | null>(null);
  const [avisoCorpo, setAvisoCorpo] = useState<string | null>(null);
  const [arrastando, setArrastando] = useState(false);
  const [guardando, setGuardando] = useState(false);
  const [guardado, setGuardado] = useState<{ ok: boolean; texto: string } | null>(null);
  const [valoresFaltando, setValoresFaltando] = useState<Record<string, string>>({});
  const [preenchido, setPreenchido] = useState<string | null>(null);
  // Valores que a base de destino já usa num campo (para escolher um válido).
  const [valoresBase, setValoresBase] = useState<Record<string, { valor: string; total: number }[] | string>>({});
  const arquivoRef = useRef<HTMLInputElement>(null);
  const cancelarRef = useRef(false);
  const [parando, setParando] = useState(false);

  useEffect(() => {
    setOrigem(window.location.origin);
    const salva = lerConexaoSalva();
    if (salva) {
      setPorta(salva.porta);
      setToken(salva.token);
    }
    detectarConectorLocal().then((local) => {
      if (!local) return;
      setModoLocal(true);
      setPorta(local.porta);
      setToken(local.token);
      conectar(local.porta, local.token);
    });
    if (lembrarComo) {
      try {
        const v = JSON.parse(localStorage.getItem(`postman_rm:${lembrarComo}`) || "null");
        if (v?.dataserver && !dataserverFixo) setDataserver(v.dataserver);
        if (v?.campoChave) setCampoChave(v.campoChave);
        if (typeof v?.cabecalhos === "string") setCabecalhosTexto(v.cabecalhos);
        if (typeof v?.coligada === "string") setColigada(v.coligada);
      } catch {
        /* preferência corrompida: ignora */
      }
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (!lembrarComo) return;
    try {
      localStorage.setItem(`postman_rm:${lembrarComo}`, JSON.stringify({ dataserver, campoChave, cabecalhos: cabecalhosTexto, coligada }));
    } catch {
      /* sem armazenamento */
    }
  }, [lembrarComo, dataserver, campoChave, cabecalhosTexto, coligada]);

  // Lote novo vindo da tela (ex.: planilha revalidada): recomeça.
  useEffect(() => {
    if (!registrosIniciais) return;
    setCorpo(registrosIniciais.length ? textoEnvelope(registrosIniciais) : "");
    setSelecionados(new Set(registrosIniciais.map((_, i) => i)));
    setMetodo(metodoInicial);
    setAba("corpo");
    setLote(null);
    setResposta(null);
  }, [registrosIniciais, metodoInicial]);

  useEffect(() => {
    if (dataserverFixo) setDataserver(dataserverPadrao);
  }, [dataserverFixo, dataserverPadrao]);

  // JSON grande: a leitura acompanha a digitação sem travar a tela.
  const corpoAdiado = useDeferredValue(corpo);
  const leitura = useMemo(() => {
    try {
      return { registros: lerRegistros(corpoAdiado), erro: null as string | null };
    } catch (e) {
      return { registros: [] as Registro[], erro: e instanceof Error ? e.message : "JSON inválido." };
    }
  }, [corpoAdiado]);
  const registros = leitura.registros;
  // Campo chave vazio: descobre pelo "id" que o GET do RM devolve (ex.: 1$_$ICMS -> CODCOLIGADA,CODTRIBUTO).
  const chaveDescoberta = useMemo(() => descobrirCampoChave(registros), [registros]);
  const campoChaveEnvio = campoChave.trim() || chaveDescoberta;
  const tiposMistos = useMemo(() => camposComTipoMisto(registros), [registros]);
  const repetidos = useMemo(
    () => (campoChaveEnvio ? repetidosPelaChave(registros, campoChaveEnvio, [...selecionados].sort((a, b) => a - b)) : []),
    [registros, campoChaveEnvio, selecionados]
  );
  const chaveErrada = useMemo(
    () => (campoChave.trim() ? chaveNaoBateComId(registros, campoChave) : { total: 0 }),
    [registros, campoChave]
  );

  // Mudou a quantidade de registros: seleciona todos de novo.
  useEffect(() => {
    setSelecionados(new Set(registros.map((_, i) => i)));
  }, [registros.length]); // eslint-disable-line react-hooks/exhaustive-deps

  const variasBases = (status?.bases?.length ?? 0) > 1;
  const suportaBases = !!status && versaoAtende(status.versao, "2.0.0");
  const suportaVarias = !!status && versaoAtende(status.versao, "2.1.0");
  const outrasInstalacoes = (status?.rm_local ?? []).filter(
    (r, i, todos) =>
      r.no_ar &&
      todos.findIndex((x) => x.instalacao === r.instalacao) === i &&
      !(status?.bases ?? []).some((b) => todos.some((x) => x.instalacao === r.instalacao && b.rm === x.endereco))
  );
  const conectorAntigo = status !== null && !versaoAtende(status.versao);
  // O campo Coligada manda no CODCOLIGADA (o da aba Cabeçalhos fica de lado).
  const cabecalhosDaAba = parsearCabecalhos(cabecalhosTexto);
  const coligadaNaAba = Object.keys(cabecalhosDaAba).some((k) => k.toUpperCase() === "CODCOLIGADA");
  const cabecalhos: Record<string, string> = coligada.trim()
    ? {
        ...Object.fromEntries(Object.entries(cabecalhosDaAba).filter(([k]) => k.toUpperCase() !== "CODCOLIGADA")),
        CODCOLIGADA: coligada.trim(),
      }
    : cabecalhosDaAba;
  const qtdCabecalhos = Object.keys(cabecalhos).length;
  const semCabecalhos = !!status && qtdCabecalhos > 0 && !versaoAtende(status.versao, "2.2.0");
  const desatualizado = !!status && !versaoAtende(status.versao, VERSAO_ATUAL);
  const raiz = PREFIXO_DS + dataserver.trim();
  const caminhoAuto =
    chave.trim() && (metodo === "GET" || metodo === "DELETE") ? `${raiz}/${chaveNaUrl(chave.trim())}` : raiz;
  const caminho = caminhoManual ?? caminhoAuto;
  const base = metodo === "GET" ? baseConsulta : baseEnvio;
  const enderecoBase = status?.bases.find((b) => b.nome === base)?.rm ?? status?.rm ?? "";
  const alvos = registros.map((r, i) => ({ r, i })).filter(({ i }) => selecionados.has(i));
  const enviar = alvos;
  const opcoesLimpeza = { removerNulos, manterId, camposNaoEnviar };
  const ocupado = progresso !== null;

  // Usuário lembrado por base (a senha nunca).
  useEffect(() => {
    if (!enderecoBase) return;
    const salvo = lerUsuariosSalvos()[enderecoBase];
    if (salvo && !usuario) setUsuario(salvo);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [enderecoBase]);

  // Trocou a base do teste: o resultado anterior era de outra base.
  useEffect(() => {
    setTesteLogin(null);
  }, [baseLogin]);

  async function chamarConector(
    rota: "/rm" | "/rm/lote" | "/rm/varios",
    pedido: Record<string, unknown>,
    baseAlvo: string = base
  ) {
    if (semCabecalhos) {
      throw new Error(
        `O conector aberto é o ${status?.versao} e não manda cabeçalhos (${Object.keys(cabecalhos).join(", ")}) ao RM. ` +
          `Atualize para o ${VERSAO_ATUAL}: siga o aviso "Conector desatualizado" em Conexão com o RM (etapa 1).`
      );
    }
    const r = await fetch(`${urlConector(porta)}${rota}`, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-Conector-Token": token.trim() },
      body: JSON.stringify({
        ...pedido,
        usuario,
        senha,
        base: baseAlvo || undefined,
        cabecalhos: qtdCabecalhos ? cabecalhos : undefined,
      }),
    });
    const dados = await r.json().catch(() => null);
    if (!dados) throw new Error("Resposta inválida do conector.");
    if (rota !== "/rm" && (!r.ok || dados.resultados === undefined)) {
      throw new Error(`${dados.erro ?? "O conector recusou o pedido."} ${dados.como_corrigir ?? ""}`.trim());
    }
    const enderecoAlvo = status?.bases.find((b) => b.nome === baseAlvo)?.rm ?? status?.rm ?? "";
    if (dados.status && dados.status !== 401 && enderecoAlvo && usuario.trim()) lembrarUsuario(enderecoAlvo, usuario.trim());
    return dados;
  }

  function tratarFalha(e: unknown) {
    const msg = e instanceof Error ? e.message : "";
    if (!msg || msg === "Failed to fetch" || msg.includes("NetworkError")) {
      setErro(
        modoLocal
          ? "Perdi o contato com o conector. A janela dele ainda está aberta? Abra de novo e clique em Reconectar."
          : mensagemConectorInacessivel(porta)
      );
      setStatus(null);
    } else {
      setErro(msg);
    }
  }

  async function conectar(portaUsar: string = porta, tokenUsar: string = token) {
    setConectando(true);
    setErro(null);
    setAvisoConexao(null);
    try {
      let portaUsada = portaUsar;
      let r: Response;
      try {
        r = await fetch(`${urlConector(portaUsar)}/status`, { headers: { "X-Conector-Token": tokenUsar.trim() } });
      } catch (e) {
        // Erro comum: a porta do RM (ex.: 8051) no lugar da do conector. Tenta a padrão.
        if (portaUsar === PORTA_PADRAO) throw e;
        r = await fetch(`${urlConector(PORTA_PADRAO)}/status`, { headers: { "X-Conector-Token": tokenUsar.trim() } });
        portaUsada = PORTA_PADRAO;
        setPorta(PORTA_PADRAO);
        setAvisoConexao(
          `O conector não estava na porta ${portaUsar}, e sim na ${PORTA_PADRAO} (a padrão): corrigi o campo. ` +
            "A porta do RM vai só no endereço das bases."
        );
      }
      const dados = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(`${dados.erro ?? "Conector recusou."} ${dados.como_corrigir ?? ""}`.trim());
      // Conector antigo (sem "bases"): uma base só, a do --rm.
      const bases = Array.isArray(dados.bases) ? dados.bases : dados.rm ? [{ nome: "", rm: dados.rm }] : [];
      setStatus({ versao: dados.versao, rm: dados.rm, bases, rm_local: Array.isArray(dados.rm_local) ? dados.rm_local : [] });
      const nomes = bases.map((b: { nome: string }) => b.nome);
      setBaseConsulta((atual) => (nomes.includes(atual) ? atual : nomes[0] ?? ""));
      setBaseEnvio((atual) => (nomes.includes(atual) ? atual : nomes[nomes.length > 1 ? 1 : 0] ?? ""));
      setBaseLogin((atual) => (nomes.includes(atual) ? atual : nomes[0] ?? ""));
      salvarConexao({ porta: portaUsada, token: tokenUsar.trim() });
    } catch (e) {
      setStatus(null);
      const msg = e instanceof Error ? e.message : "";
      if (msg && msg !== "Failed to fetch" && !msg.includes("NetworkError")) {
        tratarFalha(e);
      } else {
        await diagnosticarFalhaDeConexao();
      }
    } finally {
      setConectando(false);
    }
  }

  /** Adiciona (e testa) uma base do RM no conector, pela tela. Fica guardada para as próximas vezes. */
  async function adicionarBase() {
    setSalvandoBase(true);
    setErro(null);
    try {
      const r = await fetch(`${urlConector(porta)}/conector/bases`, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Conector-Token": token.trim() },
        body: JSON.stringify({ nome: novaBaseNome.trim(), endereco: novaBaseEndereco.trim() }),
      });
      const dados = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(`${dados.erro ?? "O conector recusou a base."} ${dados.como_corrigir ?? ""}`.trim());
      // A base recém-adicionada é a que a pessoa quer testar e consultar agora
      // (a de envio não muda sozinha: gravar numa base nova é decisão explícita).
      const nova = novaBaseNome.trim();
      setNovaBaseNome("");
      setNovaBaseEndereco("");
      await conectar();
      setBaseLogin(nova);
      setBaseConsulta(nova);
      setTesteLogin(null);
    } catch (e) {
      tratarFalha(e);
    } finally {
      setSalvandoBase(false);
    }
  }

  async function removerBase(nome: string) {
    if (!window.confirm(`Remover a base "${nome}" do conector? (não mexe em nada no RM)`)) return;
    try {
      const r = await fetch(`${urlConector(porta)}/conector/bases/remover`, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Conector-Token": token.trim() },
        body: JSON.stringify({ nome }),
      });
      const dados = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(dados.erro ?? "Não foi possível remover.");
      await conectar();
    } catch (e) {
      tratarFalha(e);
    }
  }

  /** Confere usuário e senha numa consulta pequena: o próprio cadastro do usuário no RM. */
  async function testarLogin(nomeBase: string = baseLogin) {
    setTestandoLogin(true);
    setTesteLogin(null);
    setErro(null);
    setBaseLogin(nomeBase);
    const dadosBase = status?.bases.find((b) => b.nome === nomeBase);
    const onde = `${nomeBase || "base padrão"}${dadosBase?.rm ? ` (${dadosBase.rm})` : ""}`;
    try {
      const r: RespostaRm = await chamarConector(
        "/rm",
        { metodo: "GET", caminho: `${PREFIXO_DS}GlbUsuarioData/${chaveNaUrl(usuario.trim())}` },
        nomeBase
      );
      const doRm = mensagemDoRm(r.corpo);
      if (r.erro) setTesteLogin({ tipo: "erro", texto: `Em ${onde}: ${r.erro} ${r.como_corrigir ?? ""}`.trim() });
      else if (r.status === 401)
        setTesteLogin({
          tipo: "erro",
          texto:
            `O RM de ${onde} recusou o login${doRm ? `: ${doRm}` : "."} ` +
            "Confira se é um usuário desta base (cada ambiente tem os seus), se tem senha do RM (usuário só com " +
            "login OIDC/Identity não entra pela API) e se não está bloqueado.",
        });
      else if (r.status === 403)
        setTesteLogin({
          tipo: "atencao",
          texto: `Login OK em ${onde}, mas o usuário não tem permissão para ler usuários (GlbUsuarioData).`,
        });
      else if (r.status && r.status < 500) {
        setTesteLogin({ tipo: "ok", texto: `Login OK em ${onde}.` });
        // Consultas passam a ir para a base testada (o envio continua onde a pessoa escolheu).
        setBaseConsulta(nomeBase);
      } else
        setTesteLogin({ tipo: "atencao", texto: `${onde} respondeu HTTP ${r.status}: ${doRm || r.dica || ""}`.trim() });
    } catch (e) {
      tratarFalha(e);
    } finally {
      setTestandoLogin(false);
    }
  }

  /** O conector está rodando? Um GET simples (sem CORS) chega nele mesmo quando o site não é aceito. */
  async function conectorResponde(p: string) {
    try {
      await fetch(`${urlConector(p)}/status`, { mode: "no-cors", cache: "no-store" });
      return true;
    } catch {
      return false;
    }
  }

  async function diagnosticarFalhaDeConexao() {
    setStatus(null);
    const reabrir =
      `O jeito mais fácil: dê dois cliques no conector_rm.py e use o Acelerador por ${ENDERECO_LOCAL} -- ele já ` +
      "abre conectado, sem depender deste endereço.";

    for (const p of porta === PORTA_PADRAO ? [porta] : [porta, PORTA_PADRAO]) {
      const ping = await pingConector(p);
      if (!ping) continue;
      if (p !== porta) setPorta(p);
      setErro(
        ping.origem_autorizada
          ? `O conector está aberto (porta ${p}) e aceita este site, mas o navegador barrou a conexão (permissão de ` +
              `"rede local"). ${reabrir}`
          : `O conector está aberto (porta ${p}), mas foi aberto para outro endereço de site, não para ${origem}. ${reabrir}`
      );
      return;
    }
    const portaViva = (await conectorResponde(porta))
      ? porta
      : porta !== PORTA_PADRAO && (await conectorResponde(PORTA_PADRAO))
        ? PORTA_PADRAO
        : null;
    if (!portaViva) {
      setErro(`${mensagemConectorInacessivel(porta)} ${reabrir}`);
      return;
    }
    if (portaViva !== porta) setPorta(portaViva);
    setErro(`Algo responde na porta ${portaViva}, mas não aceitou este site (provável conector antigo). ${reabrir}`);
  }

  async function executar(soUm = false) {
    setErro(null);
    setResposta(null);
    setGuardado(null);
    setLote(null);
    setPreenchido(null);
    setValoresBase({});
    cancelarRef.current = false;
    setParando(false);
    if (metodo === "GET") return consultar();
    if (metodo === "DELETE") return excluir();
    return enviarLote(soUm);
  }

  async function consultar() {
    setProgresso({ feitos: 0, total: 1, rotulo: "Consultando..." });
    setFiltrados(null);
    try {
      const dados: RespostaRm = await chamarConector("/rm", {
        metodo: "GET",
        caminho,
        parametros: parsearParametros(parametros),
      });
      // Filtro de coligada: fica só o que é da coligada escolhida (o RM pode devolver todas).
      if (dados.ok && coligada.trim() && dados.corpo && typeof dados.corpo === "object") {
        const lista = extrairRegistros(dados.corpo);
        const ficam = lista.filter((r) => daColigada(r, coligada));
        if (ficam.length !== lista.length) {
          dados.corpo = { messages: [], length: ficam.length, data: ficam };
          setFiltrados({ total: lista.length, ficaram: ficam.length });
        }
      }
      if (dados.ok && trazerCompleto && !chave.trim()) {
        const lista = extrairRegistros(dados.corpo);
        if (lista.length > MAX_GET_COMPLETO) {
          setErro(`A consulta trouxe ${lista.length} registros; o "completo" busca no máximo ${MAX_GET_COMPLETO}. Filtre mais.`);
        } else {
          dados.corpo = { messages: [], length: lista.length, data: await trazerCompletos(lista) };
        }
      }
      setResposta(dados);
    } catch (e) {
      tratarFalha(e);
    } finally {
      setProgresso(null);
    }
  }

  /** Um GET por registro, com as tabelas filhas. Conector 2.1+: vários ao mesmo tempo. */
  async function trazerCompletos(lista: Registro[]): Promise<Registro[]> {
    const completos: Registro[] = [...lista];
    const comChave = lista.map((r, i) => ({ i, k: chaveDoRegistro(r, campoChave) })).filter((x) => x.k);
    const pacote = suportaVarias ? 30 : 1;
    for (let ini = 0; ini < comChave.length; ini += pacote) {
      if (cancelarRef.current) break;
      const parte = comChave.slice(ini, ini + pacote);
      setProgresso({ feitos: ini, total: comChave.length, rotulo: "Trazendo completo (com os itens)..." });
      if (suportaVarias) {
        const r = await chamarConector("/rm/varios", {
          chamadas: parte.map(({ k }) => ({ caminho: `${raiz}/${chaveNaUrl(k)}` })),
          paralelo: PARALELO,
        });
        (r.resultados as { indice: number; ok: boolean; corpo?: unknown }[]).forEach((res) => {
          const achado = res.ok ? extrairRegistros(res.corpo)[0] : undefined;
          if (achado) completos[parte[res.indice - 1].i] = achado;
        });
      } else {
        const um: RespostaRm = await chamarConector("/rm", { metodo: "GET", caminho: `${raiz}/${chaveNaUrl(parte[0].k)}` });
        const achado = um.ok ? extrairRegistros(um.corpo)[0] : undefined;
        if (achado) completos[parte[0].i] = achado;
      }
    }
    return completos;
  }

  async function excluir() {
    if (!chave.trim() && caminhoManual === null) {
      setErro("Informe a chave do registro a excluir.");
      return;
    }
    if (!window.confirm(`Excluir no RM${base ? ` (base ${base})` : ""}?\n\n${caminho}\n\nNão dá para desfazer pelo Acelerador.`)) return;
    setProgresso({ feitos: 0, total: 1, rotulo: "Excluindo..." });
    try {
      setResposta(await chamarConector("/rm", { metodo: "DELETE", caminho }));
    } catch (e) {
      tratarFalha(e);
    } finally {
      setProgresso(null);
    }
  }

  /** Campos que só vão na inclusão: a senha e os padrões de inclusão (o conector os tira de todo PUT). */
  const camposSoInclusao = [...(campoSenha ? [campoSenha] : []), ...Object.keys(padroesInclusao ?? {})];

  /** Registro pronto para o envio: limpo, com a senha e os padrões de inclusão só no POST. */
  function prepararEnvio(r: Registro): Registro {
    const limpo = limparParaEnvio(r, opcoesLimpeza);
    for (const [campo, valor] of Object.entries(padroesInclusao ?? {})) {
      if (metodo === "PUT") delete limpo[campo];
      else if (metodo === "POST" && (limpo[campo] === undefined || limpo[campo] === null)) limpo[campo] = valor;
    }
    if (!campoSenha) return limpo;
    const atual = limpo[campoSenha];
    if (atual === null || atual === undefined || String(atual).trim() === "") delete limpo[campoSenha];
    if (metodo === "PUT") delete limpo[campoSenha]; // alterar não troca a senha
    else if (metodo === "POST" && !(campoSenha in limpo) && senhaInicial) limpo[campoSenha] = senhaInicial;
    return limpo;
  }

  function mascararSenha(r: Registro): Registro {
    return campoSenha && campoSenha in r ? { ...r, [campoSenha]: "••••••" } : r;
  }

  const duplicados = (lote?.itens ?? []).filter(
    (it) => !it.ok && /chave duplicada|duplicate key|violation of primary key/i.test(`${it.erro ?? ""} ${JSON.stringify(it.resposta ?? "")}`)
  ).length;

  // Campos que o RM disse faltar (ex.: NIVELESTOQUE não permite null) ou com valor inválido, com quantos registros.
  const faltando = useMemo(() => {
    const conhecidos = [...new Set(registros.flatMap((r) => Object.keys(r)))];
    const conta = new Map<string, { n: number; modo: "faltou" | "invalido" }>();
    for (const it of lote?.itens ?? []) {
      if (it.ok) continue;
      const texto = `${it.erro ?? ""} ${JSON.stringify(it.resposta ?? "")}`;
      const achados: [string, "faltou" | "invalido"][] = [
        ...camposQueFaltaram(texto).map((c) => [c, "faltou"] as [string, "faltou"]),
        ...camposComValorInvalido(texto, conhecidos).map((c) => [c.toUpperCase(), "invalido"] as [string, "invalido"]),
      ];
      for (const [c, modo] of achados) {
        if (campoSenha && c === campoSenha.toUpperCase()) continue; // a senha tem o campo próprio
        const atual = conta.get(c);
        conta.set(c, { n: (atual?.n ?? 0) + 1, modo: atual?.modo === "invalido" ? "invalido" : modo });
      }
    }
    return [...conta.entries()].map(([c, v]) => ({ campo: c, ...v }));
  }, [lote, campoSenha, registros]);

  /** O RM devolve o nome em maiúsculas; usa a grafia que o JSON já tiver, se tiver. */
  function nomeNoJson(campoRm: string) {
    return registros.flatMap((r) => Object.keys(r)).find((k) => k.toUpperCase() === campoRm) ?? campoRm;
  }

  function preencherFaltando(campoFalta: string, modo: "faltou" | "invalido") {
    const valor = valoresFaltando[campoFalta] ?? "";
    if (!valor.trim()) return;
    const nome = nomeNoJson(campoFalta);
    if (modo === "invalido") {
      // Valor recusado: troca em todos os selecionados.
      setCorpo(textoEnvelope(registros.map((r, i) => (selecionados.has(i) ? definirCampo(r, nome, valor) : r))));
      setPreenchido(`${nome} = ${valor} nos ${selecionados.size} registro(s) selecionado(s). Clique em incluir de novo.`);
      return;
    }
    const antes = registros.filter((r, i) => selecionados.has(i) && (r[nome] === undefined || r[nome] === null || String(r[nome]).trim() === "")).length;
    setCorpo(textoEnvelope(preencherOndeFalta(registros, nome, valor, selecionados)));
    setPreenchido(`${nome} = ${valor} em ${antes} registro(s) selecionado(s) que não tinham. Clique em incluir de novo.`);
  }

  /** GET na base de destino: que valores ela usa nesse campo? */
  async function verValoresDaBase(campoRm: string) {
    const nome = nomeNoJson(campoRm);
    setValoresBase((v) => ({ ...v, [campoRm]: "Consultando a base..." }));
    try {
      const dados: RespostaRm = await chamarConector("/rm", { metodo: "GET", caminho: raiz });
      if (!dados.ok) throw new Error(mensagemDoRm(dados.corpo) || `O RM respondeu HTTP ${dados.status}.`);
      let lista = extrairRegistros(dados.corpo).filter((r) => daColigada(r, coligada));
      let valores = valoresDoCampo(lista, nome);
      if (!valores.length && lista.length) {
        // A lista pode não trazer o campo: busca alguns registros completos pela chave.
        const chaves = lista.map((r) => chaveDoRegistro(r, campoChaveEnvio)).filter(Boolean).slice(0, 5);
        const completos: Registro[] = [];
        for (const k of chaves) {
          const um: RespostaRm = await chamarConector("/rm", { metodo: "GET", caminho: `${raiz}/${chaveNaUrl(k)}` });
          if (um.ok) completos.push(...extrairRegistros(um.corpo));
        }
        lista = completos;
        valores = valoresDoCampo(lista, nome);
      }
      setValoresBase((v) => ({
        ...v,
        [campoRm]: valores.length
          ? valores
          : lista.length
            ? `Os registros desta base não trazem ${nome} preenchido.`
            : `Esta base ainda não tem nenhum registro${coligada.trim() ? ` na coligada ${coligada.trim()}` : ""} para comparar: cadastre um pelo RM e veja o valor.`,
      }));
    } catch (e) {
      setValoresBase((v) => ({ ...v, [campoRm]: e instanceof Error ? e.message : "Não consegui consultar a base." }));
    }
  }

  /** soUm: "Testar com 1" -- manda só o primeiro selecionado. */
  async function enviarLote(soUm = false) {
    const enviar = soUm ? alvos.slice(0, 1) : alvos;
    if (leitura.erro) return setErro(leitura.erro);
    if (enviar.length === 0) return setErro("Nenhum registro selecionado no corpo.");
    if (campoSenha && metodo === "POST") {
      const semSenha = enviar.filter(({ r }) => !(campoSenha in prepararEnvio(r))).length;
      if (semSenha > 0) {
        setAba("opcoes");
        return setErro(
          `${semSenha} registro(s) sem ${campoSenha}: o RM exige senha para incluir usuário. Informe a ` +
            "\"Senha inicial para usuários novos\" em Opções de envio (ou preencha SENHA no JSON)."
        );
      }
    }
    if (!dataserver.trim() && caminhoManual === null) return setErro("Informe o DataServer.");
    const precisaChave = metodo === "PUT" || (seExistir !== "erro" && !conectorAntigo);
    if (precisaChave && !campoChaveEnvio)
      return setErro(
        "Informe o campo chave (ex.: CODCOLIGADA,CODTRIBUTO): com ele o site confere se o registro já existe. " +
          "Os registros não trazem o \"id\" do GET para descobrir sozinho."
      );
    const acao = metodo === "POST" ? "Incluir" : "Alterar";
    const extra =
      metodo === "POST" && !conectorAntigo && seExistir !== "erro"
        ? `\nO que já existir no RM será ${seExistir === "pular" ? "pulado" : "alterado (PUT)"}.`
        : "";
    if (!window.confirm(`${acao} ${enviar.length} registro(s) no RM${base ? ` -- base ${base}` : ""}?\n\n${metodo} ${caminho}${extra}\n\nConfira se é o ambiente certo (de preferência homologação).`)) return;

    const itens: ItemLote[] = [];
    const inicio = performance.now();
    let interrompido = false;
    try {
      for (let ini = 0; ini < enviar.length; ini += TAMANHO_PACOTE) {
        if (cancelarRef.current) {
          interrompido = true;
          break;
        }
        const parte = enviar.slice(ini, ini + TAMANHO_PACOTE);
        setProgresso({ feitos: ini, total: enviar.length, rotulo: `${acao === "Incluir" ? "Incluindo" : "Alterando"} no RM...` });
        const dados = await chamarConector("/rm/lote", {
          metodo,
          caminho,
          registros: parte.map(({ r }) => prepararEnvio(r)),
          campos_so_inclusao: camposSoInclusao.length ? camposSoInclusao : undefined,
          campo_chave: campoChaveEnvio || null,
          parar_no_erro: pararNoErro,
          se_existir: metodo === "POST" && !conectorAntigo ? seExistir : undefined,
          paralelo: PARALELO,
        });
        for (const it of dados.resultados as ItemLote[]) itens.push({ ...it, indice: parte[it.indice - 1].i + 1 });
        if (pararNoErro && dados.falhas > 0) break;
        if (dados.nao_enviados > 0 && !pararNoErro) {
          interrompido = true; // RM fora do ar no meio do pacote
          break;
        }
      }
    } catch (e) {
      tratarFalha(e);
      interrompido = true;
    } finally {
      setProgresso(null);
    }
    if (!itens.length) return;
    setLote({
      total: enviar.length,
      sucesso: itens.filter((x) => x.ok).length,
      falhas: itens.filter((x) => !x.ok).length,
      pulados: itens.filter((x) => x.acao === "pulado").length,
      itens,
      segundos: (performance.now() - inicio) / 1000,
      interrompido,
      campoChave: campoChaveEnvio,
      seExistir: metodo === "POST" && !conectorAntigo ? seExistir : null,
    });
    // O que deu certo sai da seleção: o próximo clique manda só o resto.
    const certos = new Set(itens.filter((x) => x.ok).map((x) => x.indice - 1));
    setSelecionados((s) => new Set([...s].filter((i) => !certos.has(i))));
  }

  /** Junta ao corpo os registros de vários arquivos .json (escolhidos ou arrastados). */
  async function anexarArquivos(lista: FileList | File[] | null) {
    const arquivos = Array.from(lista ?? []);
    if (!arquivos.length) return;
    if (leitura.erro && corpo.trim()) return setErro("Corrija o JSON do corpo antes de anexar.");
    setErro(null);
    setAvisoCorpo(null);
    const json = arquivos.filter((f) => /\.json$/i.test(f.name) || f.type.includes("json"));
    const ignorados = arquivos.filter((f) => !json.includes(f)).map((f) => f.name);
    const invalidos: string[] = [];
    const vazios: string[] = [];
    const novos: Registro[] = [];
    let lidos = 0;
    for (const f of json) {
      try {
        const regs = lerRegistros(await lerArquivoJson(f));
        if (!regs.length) vazios.push(f.name);
        else lidos++;
        novos.push(...regs);
      } catch {
        invalidos.push(f.name);
      }
    }
    if (novos.length) {
      setCorpo(textoEnvelope([...lerRegistros(corpo || "[]"), ...novos]));
      setMetodo((m) => (m === "GET" || m === "DELETE" ? "POST" : m));
      setAba("corpo");
    }
    const partes = [
      novos.length ? `${lidos} arquivo(s) anexado(s): ${novos.length} registro(s) no corpo.` : "",
      invalidos.length ? `Não são JSON válidos (não anexados): ${invalidos.join(", ")}.` : "",
      vazios.length ? `Sem registros: ${vazios.join(", ")}.` : "",
      ignorados.length ? `Ignorei o que não é .json: ${ignorados.join(", ")}.` : "",
    ].filter(Boolean);
    if (invalidos.length && !novos.length) setErro(partes.join(" "));
    else setAvisoCorpo(partes.join(" ") || null);
    if (arquivoRef.current) arquivoRef.current.value = "";
  }

  async function guardarNaBiblioteca() {
    if (!guardarResposta || !resposta?.corpo) return;
    const regs = extrairRegistros(semCampoSenha(resposta.corpo, campoSenha));
    if (!regs.length) return;
    setGuardando(true);
    setGuardado(null);
    try {
      const origem = `GET ${dataserver.trim() || caminho}${base ? ` (base ${base})` : ""}`;
      setGuardado({ ok: true, texto: await guardarResposta.guardar(regs, origem) });
    } catch (e) {
      setGuardado({ ok: false, texto: e instanceof Error ? e.message : "Não foi possível guardar." });
    } finally {
      setGuardando(false);
    }
  }

  function usarResposta(anexar: boolean) {
    if (!resposta?.corpo) return;
    // Sem a senha: a que vem do RM é criptografada e não serve como senha de inclusão.
    const novos = extrairRegistros(semCampoSenha(resposta.corpo, campoSenha));
    if (!novos.length) return setErro("A resposta não tem registros (data vazio).");
    setCorpo(textoEnvelope(anexar ? [...registros, ...novos] : novos));
    setMetodo("POST");
    setChave("");
    setCaminhoManual(null);
    setAba("corpo");
    setResposta(null);
  }

  function aplicarColigada() {
    const n = Number(coligadaNova);
    if (!Number.isInteger(n) || n <= 0) return setErro("Informe a coligada de destino (número).");
    setCorpo(textoEnvelope(registros.map((r) => trocarColigada(r, n, tambemContas))));
  }

  async function copiar(texto: string, id: string) {
    try {
      await navigator.clipboard.writeText(texto);
      setCopiado(id);
      setTimeout(() => setCopiado(null), 1500);
    } catch {
      setErro("O navegador bloqueou a cópia: selecione o texto e copie manualmente.");
    }
  }

  function baixarJson(texto: string, nome: string) {
    baixarBlob(new Blob([texto], { type: "application/json;charset=utf-8" }), nome);
  }

  const { campo, rotulo, botaoSecundario: botaoSec } = estilo;
  // Resposta grande (até 50 MB): o texto é montado uma vez por resposta, não a cada digitação.
  const textoCompleto = useMemo(
    () => (resposta?.corpo !== undefined ? textoResposta(semCampoSenha(resposta.corpo, campoSenha)) : ""),
    [resposta, campoSenha],
  );
  const textoPrevia = textoCompleto.length > MAX_PREVIA ? `${textoCompleto.slice(0, MAX_PREVIA)}\n...` : textoCompleto;
  const podeExecutar =
    !!status && !!usuario.trim() && !!senha && !ocupado && (!!dataserver.trim() || caminhoManual !== null);
  const previa = enviar[0] ? JSON.stringify(mascararSenha(prepararEnvio(enviar[0].r)), null, 2) : "";
  const textoBotao =
    metodo === "GET"
      ? "Consultar"
      : metodo === "DELETE"
        ? "Excluir"
        : `${metodo === "POST" ? "Incluir" : "Alterar"} ${enviar.length} registro${enviar.length === 1 ? "" : "s"}`;
  const pendencia = !status
    ? "Conecte ao conector (etapa 1)."
    : status.bases.length === 0
      ? "Adicione uma base do RM (etapa 1)."
      : !usuario.trim() || !senha
        ? "Informe usuário e senha do RM (etapa 1)."
        : null;

  const seloConexao = conectando ? (
    <Selo tipo="neutro">Conectando...</Selo>
  ) : status ? (
    <Selo tipo="ok">
      <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" /> Conectado · conector {status.versao}
      {desatualizado && <> · atualize para {VERSAO_ATUAL}</>}
    </Selo>
  ) : (
    <Selo tipo="erro">Desconectado</Selo>
  );

  return (
    <div className="space-y-4">
      {/* ================================================================ 1. Conexão */}
      <Secao
        numero={numerar ? 1 : undefined}
        titulo="Conexão com o RM"
        descricao="O conector (na sua máquina) fala com o RM. Usuário e senha vão direto para o RM e não são guardados."
        direita={seloConexao}
      >
        {!modoLocal && !status && (
          <Aviso tipo="info" className="mb-4">
            <strong>Jeito mais fácil:</strong> baixe o{" "}
            <a href="/conector/conector_rm.py" download className="font-medium underline">
              conector_rm.py
            </a>{" "}
            e dê dois cliques. Ele abre o Acelerador em <code>{ENDERECO_LOCAL}</code> <strong>já conectado</strong> --
            sem código, sem porta e sem bloqueio do navegador.
          </Aviso>
        )}

        <div className="flex flex-wrap items-end gap-3">
          {modoLocal ? (
            <div className="flex items-center gap-2 self-center text-xs text-ink">
              <Selo tipo="neutro">Aberto pelo conector</Selo>
              {!status && !conectando && (
                <button onClick={() => conectar()} className={botaoSec}>
                  Reconectar
                </button>
              )}
            </div>
          ) : (
            <>
              <label className="flex flex-col gap-1">
                <span className={rotulo} title="A porta do conector na sua máquina (linha 'Porta:' da janela). Não é a porta do RM.">
                  Porta do conector
                </span>
                <input
                  value={porta}
                  onChange={(e) => setPorta(e.target.value.replace(/\D/g, ""))}
                  placeholder={PORTA_PADRAO}
                  className={`${campo} w-24`}
                />
              </label>
              <label className="flex flex-col gap-1">
                <span className={rotulo}>Código de pareamento</span>
                <input
                  value={token}
                  onChange={(e) => setToken(e.target.value.toUpperCase())}
                  placeholder="da janela do conector"
                  className={`${campo} w-40 font-mono`}
                />
              </label>
              <button
                onClick={() => conectar()}
                disabled={!token.trim() || !porta || conectando}
                className={estilo.botao}
              >
                {conectando ? "Conectando..." : status ? "Reconectar" : "Conectar"}
              </button>
            </>
          )}
          <label className="flex flex-col gap-1">
            <span className={rotulo}>Usuário do RM</span>
            <input
              value={usuario}
              onChange={(e) => {
                setUsuario(e.target.value);
                setTesteLogin(null);
              }}
              autoComplete="off"
              className={`${campo} w-40`}
            />
          </label>
          <label className="flex flex-col gap-1">
            <span className={rotulo}>Senha</span>
            <input
              type="password"
              value={senha}
              onChange={(e) => {
                setSenha(e.target.value);
                setTesteLogin(null);
              }}
              autoComplete="new-password"
              className={`${campo} w-40`}
            />
          </label>
          {variasBases && (
            <label className="flex flex-col gap-1">
              <span className={rotulo}>Testar na base</span>
              <select
                value={baseLogin}
                onChange={(e) => setBaseLogin(e.target.value)}
                className={`${campo} w-auto font-mono`}
                title={status?.bases.find((b) => b.nome === baseLogin)?.rm}
              >
                {status?.bases.map((b) => (
                  <option key={b.nome} value={b.nome}>
                    {b.nome} — {b.rm.replace(/^https?:\/\//, "")}
                  </option>
                ))}
              </select>
            </label>
          )}
          <button
            onClick={() => testarLogin()}
            disabled={!status || !status.bases.length || !usuario.trim() || !senha || testandoLogin || ocupado}
            className={botaoSec}
            title="Faz uma consulta pequena no RM (o seu próprio usuário) para conferir usuário e senha"
          >
            {testandoLogin ? "Testando..." : "Testar login"}
          </button>
          {!modoLocal && (
            <button onClick={() => setComoAbrir((v) => !v)} className={`${botaoSec} ml-auto`}>
              {comoAbrir ? "Fechar ajuda" : "Como abrir o conector"}
            </button>
          )}
        </div>
        {testeLogin && (
          <Aviso tipo={testeLogin.tipo === "ok" ? "sucesso" : testeLogin.tipo === "atencao" ? "atencao" : "erro"} className="mt-3">
            {testeLogin.texto}
          </Aviso>
        )}

        {status && (
          <div className="mt-4 rounded-lg border border-line bg-paper p-3">
            <p className="text-xs font-semibold text-ink">Bases do RM</p>
            {status.bases.length === 0 ? (
              <p className="mt-1 text-xs text-amber-800 dark:text-amber-300">Nenhuma base ainda: adicione abaixo.</p>
            ) : (
              <ul className="mt-2 divide-y divide-line text-xs">
                {status.bases.map((b) => (
                  <li key={b.nome || b.rm} className="flex flex-wrap items-center gap-x-2 gap-y-1 py-1.5">
                    <span
                      className={`h-2.5 w-2.5 shrink-0 rounded-full ${
                        !b.teste ? "bg-line" : b.teste.rest ? "bg-emerald-500" : "bg-red-500"
                      }`}
                      title={b.teste?.mensagem}
                    />
                    <span className="font-mono font-bold text-ink">{b.nome || "base"}</span>
                    <span className="font-mono text-muted">{b.rm}</span>
                    {b.alias && <Selo tipo="neutro">alias {b.alias}</Selo>}
                    {b.teste && (
                      <span className={b.teste.rest ? "text-emerald-700 dark:text-emerald-300" : "text-red-700 dark:text-red-300"}>
                        {b.teste.mensagem}
                        {!b.teste.rest && b.teste.como_corrigir && ` ${b.teste.como_corrigir}`}
                      </span>
                    )}
                    {status.bases.some((o) => o.nome !== b.nome && o.rm === b.rm) && (
                      <Selo tipo="neutro">mesmo endereço de outra base</Selo>
                    )}
                    <span className="ml-auto flex gap-3">
                      {b.teste?.rest !== false && (
                        <button
                          onClick={() => testarLogin(b.nome)}
                          disabled={!usuario.trim() || !senha || testandoLogin || ocupado}
                          className="text-muted underline hover:text-ink disabled:no-underline disabled:opacity-50"
                          title={!usuario.trim() || !senha ? "Preencha usuário e senha acima" : `Testar login em ${b.rm}`}
                        >
                          testar login
                        </button>
                      )}
                      {suportaBases && b.nome && (
                        <button onClick={() => removerBase(b.nome)} className="text-muted underline hover:text-ink">
                          remover
                        </button>
                      )}
                    </span>
                  </li>
                ))}
              </ul>
            )}
            {suportaBases && (
              <div className="mt-3 flex flex-wrap items-end gap-2 border-t border-line pt-3">
                <label className="flex flex-col gap-1">
                  <span className={rotulo}>Nome da base</span>
                  <input
                    value={novaBaseNome}
                    onChange={(e) => setNovaBaseNome(e.target.value.toLowerCase().replace(/[^a-z0-9_-]/g, "-"))}
                    placeholder="ex.: cliente-hml"
                    className={`${campo} w-40 font-mono text-xs`}
                  />
                </label>
                <label className="flex min-w-[16rem] flex-1 flex-col gap-1">
                  <span className={rotulo}>Endereço do RM (servidor + porta do REST)</span>
                  <input
                    value={novaBaseEndereco}
                    onChange={(e) => setNovaBaseEndereco(e.target.value)}
                    placeholder="ex.: https://rm.cliente.com.br:8051 ou http://localhost:8051"
                    className={`${campo} font-mono text-xs`}
                  />
                </label>
                <button
                  onClick={adicionarBase}
                  disabled={!novaBaseNome.trim() || !novaBaseEndereco.trim() || salvandoBase}
                  className={estilo.botao}
                >
                  {salvandoBase ? "Testando..." : "Adicionar base"}
                </button>
                <p className="basis-full text-[11px] text-muted">
                  O conector testa se o RM responde antes de guardar (sem senha). Cliente em VPN: conecte a VPN antes.
                  Endereço = servidor + <code>HTTPPort</code> do RM.Host (padrão 8051).
                </p>
              </div>
            )}
            {outrasInstalacoes.length > 0 && (
              <p className="mt-2 text-[11px] text-muted">
                Também há RM neste computador fora do conector:{" "}
                {outrasInstalacoes.map((r) => `${r.instalacao} = ${r.endereco}${r.alias ? ` (alias ${r.alias})` : ""}`).join(" · ")}.
              </p>
            )}
          </div>
        )}

        {avisoConexao && <Aviso tipo="atencao" className="mt-3">{avisoConexao}</Aviso>}
        {desatualizado && (
          <Aviso tipo="atencao" className="mt-3">
            <p>
              <strong>Conector desatualizado:</strong> o aberto nesta máquina é o {status?.versao}; o atual é o{" "}
              {VERSAO_ATUAL}
              {conectorAntigo
                ? ' (sem várias bases e sem "se já existir")'
                : " (o novo manda cabeçalhos como CODCOLIGADA, que locais de estoque e tributos exigem)"}
              . Para atualizar:
            </p>
            <ol className="mt-1 list-decimal space-y-0.5 pl-5">
              <li>
                Baixe o conector novo e salve na <strong>mesma pasta</strong> do atual. Se o navegador salvar como{" "}
                <code>conector_rm (1).py</code>, tudo bem: o atalho <code>abrir_conector.bat</code> abre o mais novo da pasta.
              </li>
              <li>
                Feche a janela preta do conector {status?.versao} (esta página perde a conexão; é normal).
              </li>
              <li>Abra de novo (dois cliques no atalho ou no arquivo novo): ele abre o Acelerador já conectado.</li>
            </ol>
            <a href="/conector/conector_rm.py" download className={`${estilo.botao} mt-2 inline-block`}>
              Baixar conector {VERSAO_ATUAL}
            </a>
          </Aviso>
        )}

        {comoAbrir && !modoLocal && (
          <div className="mt-4 rounded-lg border border-line bg-paper p-3 text-xs text-muted">
            <p className="font-semibold text-ink">Modo alternativo: usar este endereço do site com o conector</p>
            <p className="mt-1">
              Depende da permissão de &quot;rede local&quot; do navegador (que a empresa pode bloquear). Se puder, prefira
              abrir pelo conector em <code>{ENDERECO_LOCAL}</code>.
            </p>
            <label className="mt-3 flex flex-col gap-1">
              <span className={rotulo}>Bases do RM (opcional; uma por linha, nome=endereço)</span>
              <textarea
                value={basesTexto}
                onChange={(e) => setBasesTexto(e.target.value)}
                rows={2}
                placeholder={"vazio = o conector procura o RM deste computador\nou: homolog=https://rm-homolog.cliente.com.br:8051"}
                className={`${campo} font-mono text-xs`}
              />
            </label>
            <label className="mt-2 flex items-center gap-2 text-ink">
              <input type="checkbox" checked={autoassinado} onChange={(e) => setAutoassinado(e.target.checked)} />
              O RM usa certificado HTTPS próprio (autoassinado)
            </label>
            <div className="mt-2 flex flex-wrap gap-2">
              <a href="/conector/conector_rm.py" download className={estilo.botao}>
                Baixar conector_rm.py
              </a>
              <button
                onClick={() =>
                  baixarBlob(
                    new Blob([atalhoWindows(basesTexto, origem, porta, autoassinado)], { type: "application/x-bat" }),
                    "abrir_conector.bat"
                  )
                }
                className={botaoSec}
              >
                Baixar atalho abrir_conector.bat
              </button>
              <button onClick={() => copiar(comandoConector(basesTexto, origem, porta, autoassinado), "cmd")} className={botaoSec}>
                {copiado === "cmd" ? "Copiado!" : "Copiar comando (terminal)"}
              </button>
            </div>
          </div>
        )}
      </Secao>

      {/* ================================================================ 2. Requisição */}
      <Secao numero={numerar ? 2 : undefined} titulo="Requisição" descricao="Monte a chamada como no Postman: método, base, caminho e corpo.">
        <div className="flex flex-wrap items-stretch gap-2">
          <select
            value={metodo}
            onChange={(e) => {
              const m = e.target.value as Metodo;
              setMetodo(m);
              setAba(m === "GET" ? "parametros" : m === "DELETE" ? "opcoes" : "corpo");
            }}
            className={`${campo} w-auto font-mono font-bold ${COR_METODO[metodo]}`}
            aria-label="Método"
          >
            <option value="GET">GET</option>
            <option value="POST">POST</option>
            <option value="PUT">PUT</option>
            <option value="DELETE">DELETE</option>
          </select>
          {variasBases && (
            <select
              value={base}
              onChange={(e) => (metodo === "GET" ? setBaseConsulta : setBaseEnvio)(e.target.value)}
              className={`${campo} w-auto`}
              aria-label={metodo === "GET" ? "Base de consulta" : "Base de envio"}
            >
              {status?.bases.map((b) => (
                <option key={b.nome} value={b.nome}>
                  {metodo === "GET" ? "de: " : "para: "}
                  {b.nome}
                </option>
              ))}
            </select>
          )}
          <input
            value={caminho}
            onChange={(e) => setCaminhoManual(e.target.value)}
            className={`${campo} min-w-[16rem] flex-1 font-mono text-xs`}
            aria-label="Caminho no RM"
          />
          {ocupado ? (
            <button
              onClick={() => {
                cancelarRef.current = true;
                setParando(true);
              }}
              disabled={parando}
              className={estilo.botaoPerigo}
            >
              {parando ? "Parando..." : "Parar"}
            </button>
          ) : (
            <>
              <button
                onClick={() => executar()}
                disabled={!podeExecutar}
                className={metodo === "DELETE" ? estilo.botaoPerigo : estilo.botao}
              >
                {textoBotao}
              </button>
              {(metodo === "POST" || metodo === "PUT") && alvos.length > 1 && (
                <button
                  onClick={() => executar(true)}
                  disabled={!podeExecutar}
                  className={botaoSec}
                  title="Manda só o primeiro selecionado, para conferir antes de mandar todos"
                >
                  Testar com 1
                </button>
              )}
            </>
          )}
        </div>
        <div className="mt-1 flex flex-wrap gap-3 text-xs text-muted">
          {pendencia && <span>{pendencia}</span>}
          {caminhoManual !== null && (
            <button onClick={() => setCaminhoManual(null)} className="underline">
              voltar ao caminho automático
            </button>
          )}
        </div>

        <div className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <label className="flex flex-col gap-1">
            <span className={rotulo}>DataServer</span>
            <input
              value={dataserver}
              onChange={(e) => {
                setDataserver(e.target.value.trim());
                setCaminhoManual(null);
              }}
              disabled={dataserverFixo}
              placeholder="nome em /rmsrestdataserver/rest/<NOME>"
              className={`${campo} font-mono text-xs`}
            />
          </label>
          <label className="flex flex-col gap-1">
            <span className={rotulo}>Campo(s) chave</span>
            <input
              value={campoChave}
              onChange={(e) => setCampoChave(e.target.value)}
              placeholder={chaveDescoberta ? `vazio = ${chaveDescoberta} (pelo id)` : "ex.: CODCOLIGADA,CODEVENTO"}
              className={`${campo} font-mono text-xs`}
            />
            {!campoChave.trim() && chaveDescoberta && (
              <span className="text-[11px] text-muted">
                Descoberto pelo &quot;id&quot; do GET: <span className="font-mono">{chaveDescoberta}</span>.{" "}
                <button type="button" onClick={() => setCampoChave(chaveDescoberta)} className="underline">
                  Usar
                </button>
              </span>
            )}
            {chaveErrada.total > 0 && chaveErrada.exemplo && (
              <span className="text-[11px] text-amber-700 dark:text-amber-300">
                Não bate com o id do RM em {chaveErrada.total} registro(s) (id {chaveErrada.exemplo.id}, chave{" "}
                {chaveErrada.exemplo.chave || "vazia"}): o &quot;já existe?&quot; não acharia o registro.
                {chaveDescoberta && chaveDescoberta !== campoChave.trim() && (
                  <>
                    {" "}
                    <button type="button" onClick={() => setCampoChave(chaveDescoberta)} className="underline">
                      Usar {chaveDescoberta}
                    </button>
                  </>
                )}
              </span>
            )}
          </label>
          {(metodo === "GET" || metodo === "DELETE") && (
            <label className="flex flex-col gap-1">
              <span className={rotulo}>Chave {metodo === "GET" ? "(opcional: um registro)" : "(obrigatória)"}</span>
              <input
                value={chave}
                onChange={(e) => {
                  setChave(e.target.value);
                  setCaminhoManual(null);
                }}
                placeholder="ex.: maria.silva ou 1$_$1"
                className={`${campo} font-mono text-xs`}
              />
            </label>
          )}
          <label className="flex flex-col gap-1">
            <span className={rotulo}>Coligada (filtro)</span>
            <input
              value={coligada}
              onChange={(e) => setColigada(e.target.value.replace(/\D/g, "").slice(0, 5))}
              inputMode="numeric"
              placeholder="todas"
              className={`${campo} font-mono text-xs`}
              aria-describedby="ajuda-coligada"
            />
          </label>
        </div>
        <p id="ajuda-coligada" className="mt-1 text-xs text-muted">
          {coligada.trim() ? (
            <>
              Só a coligada <strong>{coligada}</strong>: vai no cabeçalho <code>CODCOLIGADA</code> e a consulta traz só os
              registros dela (cadastros sem coligada, como usuários, não são afetados). No envio, cada registro vai com a
              própria coligada.
            </>
          ) : (
            <>Coligada vazia: sem filtro. Para DataServers por coligada (locais de estoque, tributos...), informe a coligada.</>
          )}
        </p>

        {/* Abas */}
        <div className="mt-5 flex gap-1 border-b border-line text-xs" role="tablist">
          {(
            [
              ["corpo", `Corpo${registros.length ? ` · ${registros.length}` : ""}`],
              ["parametros", "Parâmetros (GET)"],
              ["cabecalhos", `Cabeçalhos${qtdCabecalhos ? ` · ${qtdCabecalhos}` : ""}`],
              ["opcoes", "Opções de envio"],
            ] as const
          ).map(([id, texto]) => (
            <button
              key={id}
              role="tab"
              aria-selected={aba === id}
              onClick={() => setAba(id)}
              className={`-mb-px border-b-2 px-3 py-2 font-medium transition ${
                aba === id ? "border-action text-ink" : "border-transparent text-muted hover:text-ink"
              }`}
            >
              {texto}
            </button>
          ))}
        </div>

        {aba === "corpo" && (
          <div className="mt-3">
            <div className="flex flex-wrap gap-2">
              <label className={`${botaoSec} cursor-pointer`}>
                Anexar arquivos .json (um ou vários)
                <input
                  ref={arquivoRef}
                  type="file"
                  accept=".json,application/json"
                  multiple
                  className="hidden"
                  onChange={(e) => anexarArquivos(e.target.files)}
                />
              </label>
              <button onClick={() => !leitura.erro && setCorpo(textoEnvelope(registros))} disabled={!!leitura.erro || !corpo} className={botaoSec}>
                Formatar (padrão do GET)
              </button>
              <button onClick={() => baixarJson(corpo, `${nomeArquivo}.json`)} disabled={!corpo} className={botaoSec}>
                Baixar corpo
              </button>
              <button onClick={() => setCorpo("")} disabled={!corpo} className={botaoSec}>
                Limpar
              </button>
            </div>
            <textarea
              value={corpo}
              onChange={(e) => setCorpo(e.target.value)}
              onDragOver={(e) => {
                if (!e.dataTransfer.types.includes("Files")) return;
                e.preventDefault();
                setArrastando(true);
              }}
              onDragLeave={() => setArrastando(false)}
              onDrop={(e) => {
                if (!e.dataTransfer.files.length) return;
                e.preventDefault();
                setArrastando(false);
                anexarArquivos(e.dataTransfer.files);
              }}
              rows={12}
              spellCheck={false}
              placeholder={'Cole o JSON no formato do GET: {"messages": [], "length": 1, "data": [ {...} ]}\nou arraste aqui um ou vários arquivos .json, ou faça um GET e clique "Usar como corpo".'}
              className={`${campo} mt-2 font-mono text-xs leading-relaxed ${arrastando ? "border-brand ring-2 ring-brand/30" : ""}`}
            />
            {leitura.erro && <p className="mt-1 text-xs text-red-600 dark:text-red-300">{leitura.erro}</p>}
            {avisoCorpo && <p className="mt-1 text-xs text-muted">{avisoCorpo}</p>}

            {registros.length > 0 && (
              <div className="mt-3">
                <div className="flex flex-wrap items-center gap-3 text-xs text-muted">
                  <span>
                    <strong className="text-ink">{selecionados.size}</strong> de {registros.length} selecionado(s)
                  </span>
                  <button onClick={() => setSelecionados(new Set(registros.map((_, i) => i)))} className="underline hover:text-ink">
                    todos
                  </button>
                  <button onClick={() => setSelecionados(new Set())} className="underline hover:text-ink">
                    nenhum
                  </button>
                </div>
                <div className="mt-1 max-h-56 overflow-auto rounded-lg border border-line">
                  <table className="w-full text-left text-xs">
                    <tbody className="divide-y divide-line">
                      {registros.slice(0, 500).map((r, i) => (
                        <tr key={i} className={selecionados.has(i) ? "bg-surface" : "bg-paper opacity-70"}>
                          <td className="w-8 px-2 py-1">
                            <input
                              type="checkbox"
                              checked={selecionados.has(i)}
                              onChange={(e) =>
                                setSelecionados((s) => {
                                  const n = new Set(s);
                                  if (e.target.checked) n.add(i);
                                  else n.delete(i);
                                  return n;
                                })
                              }
                              aria-label={`Selecionar registro ${i + 1}`}
                            />
                          </td>
                          <td className="w-10 px-2 py-1 font-mono text-muted">{i + 1}</td>
                          <td className="px-2 py-1 font-mono text-ink">{chaveDoRegistro(r, campoChave) || "—"}</td>
                          <td className="px-2 py-1 text-ink">{descricaoDoRegistro(r)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}

            {coligada.trim() && registros.some((r) => !daColigada(r, coligada)) && (
              <div className="mt-2 flex flex-wrap items-center gap-2 rounded-lg border border-amber-300/60 bg-amber-50 px-3 py-2 text-xs text-amber-900 dark:bg-amber-950/30 dark:text-amber-200">
                {registros.filter((r) => !daColigada(r, coligada)).length} registro(s) do corpo são de outra coligada (filtro:{" "}
                {coligada}).
                <button
                  onClick={() => setSelecionados(new Set(registros.flatMap((r, i) => (daColigada(r, coligada) ? [i] : []))))}
                  className={botaoSec}
                >
                  Selecionar só os da coligada {coligada}
                </button>
              </div>
            )}

            {tiposMistos.length > 0 && (
              <Aviso tipo="atencao" className="mt-3">
                {tiposMistos.map(({ campo: c, emTexto, emNumero }) => (
                  <p key={c}>
                    <span className="font-mono">{c}</span> vem como texto (ex.: &quot;1&quot;) em {emTexto} registro(s) e como
                    número em {emNumero}: o RM pode não entender o texto e tratar como vazio (&quot;não permite valores
                    nulls&quot;).{" "}
                    <button
                      type="button"
                      onClick={() => setCorpo(textoEnvelope(converterParaNumero(registros, c)))}
                      className="underline"
                    >
                      Converter para número
                    </button>
                  </p>
                ))}
              </Aviso>
            )}
            {registros.length > 0 && repetidos.length > 0 && (
                <Aviso tipo="atencao" className="mt-3">
                  {repetidos.length} registro(s) selecionado(s) repetem a chave de outro ({campoChaveEnvio}) -- o mesmo
                  registro iria duas vezes e a segunda volta erro.{" "}
                  <button
                    type="button"
                    onClick={() => {
                      const fora = new Set(repetidos);
                      setCorpo(textoEnvelope(registros.filter((_, i) => !fora.has(i))));
                    }}
                    className="underline"
                  >
                    Tirar os repetidos (fica o primeiro de cada chave)
                  </button>
                </Aviso>
            )}
            {registros.length > 0 && (
              <AjustesCorpo
                registros={registros}
                selecionados={selecionados}
                onRegistros={(novos) => setCorpo(textoEnvelope(novos))}
                onSelecionados={setSelecionados}
                camposProtegidos={campoSenha ? [campoSenha] : []}
              />
            )}

            {permitirTrocarColigada && registros.length > 0 && (
              <div className="mt-3 flex flex-wrap items-end gap-3 rounded-lg border border-line bg-paper p-3 text-xs">
                <label className="flex flex-col gap-1">
                  <span className={rotulo}>Trocar para a coligada</span>
                  <input value={coligadaNova} onChange={(e) => setColigadaNova(e.target.value.replace(/\D/g, ""))} className={`${campo} w-24`} />
                </label>
                <label className="flex items-center gap-2 text-ink">
                  <input type="checkbox" checked={tambemContas} onChange={(e) => setTambemContas(e.target.checked)} />
                  também a coligada das contas (CODCOLCONTA)
                </label>
                <button onClick={aplicarColigada} disabled={!coligadaNova} className={botaoSec}>
                  Aplicar em todos os registros
                </button>
              </div>
            )}
          </div>
        )}

        {aba === "parametros" && (
          <div className="mt-3">
            <textarea
              value={parametros}
              onChange={(e) => setParametros(e.target.value)}
              rows={3}
              placeholder={"um por linha, nome=valor\nfilter=CODCOLIGADA = 1"}
              className={`${campo} font-mono text-xs`}
            />
            <label className="mt-2 flex items-center gap-2 text-xs text-ink">
              <input type="checkbox" checked={trazerCompleto} onChange={(e) => setTrazerCompleto(e.target.checked)} />
              Trazer completo, com as tabelas filhas (um GET por registro, até {MAX_GET_COMPLETO}
              {suportaVarias ? `, ${PARALELO} ao mesmo tempo` : ""})
            </label>
          </div>
        )}

        {aba === "cabecalhos" && (
          <div className="mt-3 space-y-2 text-xs">
            <textarea
              value={cabecalhosTexto}
              onChange={(e) => setCabecalhosTexto(e.target.value)}
              rows={3}
              spellCheck={false}
              placeholder={"um por linha, nome: valor\nCODCOLIGADA: 1\nAlias: CorporeRM"}
              className={`${campo} font-mono text-xs`}
            />
            <p className="text-muted">
              Vão em toda chamada ao RM, como os <em>Headers</em> do Postman (o usuário e a senha o conector põe sozinho).{" "}
              <code>CODCOLIGADA</code> é o contexto da coligada: DataServers por coligada (locais de estoque, tributos...)
              dão erro sem ele. No envio em massa ele acompanha a coligada de cada registro. <code>Alias</code> escolhe a
              base do RM quando o servidor tem mais de uma (ex.: <code>CorporeRM</code>).
            </p>
            {coligada.trim() && coligadaNaAba && (
              <p className="text-amber-700 dark:text-amber-300">
                O <code>CODCOLIGADA</code> desta aba não é usado: vale o campo <strong>Coligada (filtro)</strong> ({coligada}).
              </p>
            )}
            {semCabecalhos && (
              <Aviso tipo="atencao">
                O conector aberto ({status?.versao}) não manda cabeçalhos: atualize para o {VERSAO_ATUAL} (veja o aviso
                &quot;Conector desatualizado&quot; em Conexão com o RM).
              </Aviso>
            )}
          </div>
        )}

        {aba === "opcoes" && (
          <div className="mt-3 grid gap-2 text-xs text-ink">
            <label className="flex flex-wrap items-center gap-2">
              Em POST, se o registro já existir no RM:
              <select
                value={conectorAntigo ? "erro" : seExistir}
                onChange={(e) => setSeExistir(e.target.value as SeExistir)}
                disabled={conectorAntigo}
                className={`${campo} w-auto py-1 text-xs`}
              >
                <option value="pular">pular (não envia)</option>
                <option value="alterar">alterar (envia PUT)</option>
                <option value="erro">enviar POST mesmo assim</option>
              </select>
            </label>
            <label className="flex items-center gap-2">
              <input type="checkbox" checked={pararNoErro} onChange={(e) => setPararNoErro(e.target.checked)} />
              Parar no primeiro erro (envia um por vez)
            </label>
            <label className="flex items-center gap-2">
              <input type="checkbox" checked={removerNulos} onChange={(e) => setRemoverNulos(e.target.checked)} />
              Não enviar campos vazios (null) -- num PUT, null apaga o valor que está no RM
            </label>
            <label className="flex items-center gap-2">
              <input type="checkbox" checked={manterId} onChange={(e) => setManterId(e.target.checked)} />
              Enviar &quot;id&quot; e &quot;parent_id&quot; do GET (normalmente não precisa)
            </label>
            {campoSenha && (
              <div className="rounded-lg border border-line bg-paper p-3">
                <label className="flex flex-wrap items-center gap-2">
                  Senha inicial para usuários novos (inclusão):
                  <input
                    type="password"
                    value={senhaInicial}
                    onChange={(e) => setSenhaInicial(e.target.value)}
                    autoComplete="new-password"
                    className={`${campo} w-48 py-1 text-xs`}
                  />
                </label>
                <p className="mt-1 text-muted">
                  O RM exige {campoSenha} para incluir. Vale para quem vier sem {campoSenha} no JSON; fica só na memória desta
                  aba. A senha <strong>nunca</strong> vai numa alteração (PUT), então alterar não troca a senha de ninguém.
                </p>
              </div>
            )}
            {camposNaoEnviar.length > 0 && <p className="text-muted">Nunca enviados: {camposNaoEnviar.join(", ")}.</p>}
            {previa && (
              <details>
                <summary className="cursor-pointer text-muted">Ver como o primeiro registro vai ser enviado (corpo para o Postman)</summary>
                <p className="mt-1 text-muted">
                  Um registro por chamada, só este corpo. PUT vai em{" "}
                  <code>
                    {raiz}/{chaveNaUrl(chaveDoRegistro(enviar[0]?.r ?? {}, campoChave) || "<chave>")}
                  </code>
                  .
                </p>
                <pre className="mt-1 max-h-64 overflow-auto rounded-lg border border-line bg-paper p-2 font-mono text-[11px]">{previa}</pre>
                <button onClick={() => copiar(previa, "previa")} className={`${botaoSec} mt-1`}>
                  {copiado === "previa" ? "Copiado!" : "Copiar corpo"}
                </button>
              </details>
            )}
          </div>
        )}
      </Secao>

      {erro && (
        <Aviso tipo="erro">
          {erro}
          {!status && modoLocal && (
            <button onClick={() => conectar()} className={`${botaoSec} ml-2`}>
              Reconectar
            </button>
          )}
        </Aviso>
      )}

      {/* ================================================================ 3. Resultado */}
      {(progresso || resposta || lote) && (
        <Secao numero={numerar ? 3 : undefined} titulo="Resultado">
          {progresso && (
            <div className="mb-3">
              <BarraProgresso feitos={progresso.feitos} total={progresso.total} rotulo={progresso.rotulo} />
              {parando && <p className="mt-1 text-xs text-muted">Parando depois do pacote atual...</p>}
            </div>
          )}

          {resposta && (
            <div>
              <div className="flex flex-wrap items-center gap-2 text-sm">
                <Selo tipo={resposta.ok ? "ok" : "erro"}>{resposta.status ? `HTTP ${resposta.status}` : "Falhou"}</Selo>
                {resposta.tempo_ms !== undefined && <span className="text-xs text-muted">{resposta.tempo_ms} ms</span>}
                {resposta.ok && resposta.corpo !== undefined && extrairRegistros(resposta.corpo).length > 0 && (
                  <>
                    <span className="text-xs text-muted">{extrairRegistros(resposta.corpo).length} registro(s)</span>
                    <button onClick={() => usarResposta(false)} className={`${estilo.botao} ml-auto py-1.5 text-xs`}>
                      Usar como corpo (para enviar)
                    </button>
                    <button onClick={() => usarResposta(true)} className={botaoSec}>
                      Anexar ao corpo
                    </button>
                    {guardarResposta && (
                      <button onClick={guardarNaBiblioteca} disabled={guardando} className={botaoSec}>
                        {guardando ? "Guardando..." : guardarResposta.rotulo}
                      </button>
                    )}
                  </>
                )}
                {resposta.corpo !== undefined && (
                  <>
                    <button onClick={() => copiar(textoResposta(semCampoSenha(resposta.corpo, campoSenha)), "resp")} className={`${botaoSec} ${resposta.ok ? "" : "ml-auto"}`}>
                      {copiado === "resp" ? "Copiado!" : "Copiar"}
                    </button>
                    <button onClick={() => baixarJson(textoResposta(semCampoSenha(resposta.corpo, campoSenha)), `${nomeArquivo}_resposta.json`)} className={botaoSec}>
                      Baixar
                    </button>
                  </>
                )}
              </div>
              {filtrados && (
                <p className="mt-2 text-xs text-muted">
                  Filtro de coligada {coligada}: ficaram <strong className="text-ink">{filtrados.ficaram}</strong> de{" "}
                  {filtrados.total} registro(s); os de outras coligadas ficaram de fora.
                </p>
              )}
              {guardado && (
                <Aviso tipo={guardado.ok ? "sucesso" : "erro"} className="mt-2">
                  {guardado.texto}
                </Aviso>
              )}
              {(resposta.erro || !resposta.ok) && (
                <Aviso tipo="erro" className="mt-2">
                  {resposta.erro ?? (mensagemDoRm(resposta.corpo) || resposta.dica)}
                  {!resposta.erro && !Object.keys(cabecalhos).some((k) => k.toUpperCase() === "CODCOLIGADA") && (
                    <span className="block">
                      Dica: DataServers por coligada (locais de estoque, tributos...) pedem o contexto da coligada. Informe{" "}
                      <code>CODCOLIGADA: 1</code> na aba <strong>Cabeçalhos</strong>, como no Postman.
                    </span>
                  )}
                  {resposta.como_corrigir && <span className="block">Como corrigir: {resposta.como_corrigir}</span>}
                </Aviso>
              )}
              {resposta.corpo !== undefined && (
                <pre className="mt-2 max-h-96 overflow-auto rounded-lg border border-line bg-paper p-3 font-mono text-xs text-ink">
                  {textoPrevia}
                </pre>
              )}
              {textoCompleto.length > MAX_PREVIA && (
                <p className="mt-1 text-xs text-muted">
                  Resposta grande: a tela mostra só o começo, mas <em>Usar como corpo</em>, <em>Guardar</em> e{" "}
                  <em>Baixar</em> levam tudo.
                </p>
              )}
              {resposta.truncado && (
                <Aviso tipo="atencao" className="mt-2">
                  A resposta passou do limite do conector {status?.versao} e chegou cortada: sem registros para usar ou
                  guardar. Atualize o conector para o {VERSAO_ATUAL} (aceita até 50 MB) ou traga menos registros (informe a
                  coligada ou um filtro em Parâmetros).
                </Aviso>
              )}
            </div>
          )}

          {lote && (
            <div>
              <div className="grid gap-2 sm:grid-cols-4">
                {[
                  ["Com sucesso", lote.sucesso - lote.pulados, "text-emerald-700 dark:text-emerald-300"],
                  ["Pulados (já existiam)", lote.pulados, "text-muted"],
                  ["Com erro", lote.falhas, lote.falhas ? "text-red-700 dark:text-red-300" : "text-muted"],
                  ["Tempo", `${lote.segundos.toFixed(1)} s`, "text-ink"],
                ].map(([titulo, valor, cor]) => (
                  <div key={titulo as string} className="rounded-lg border border-line bg-paper p-3">
                    <p className="text-[11px] text-muted">{titulo}</p>
                    <p className={`font-display text-2xl font-bold ${cor}`}>{valor}</p>
                  </div>
                ))}
              </div>
              {lote.interrompido && (
                <Aviso tipo="atencao" className="mt-2">
                  O envio parou antes do fim ({lote.itens.length} de {lote.total}). O que deu certo saiu da seleção: clique de
                  novo para mandar o restante.
                </Aviso>
              )}
              {duplicados > 0 && (
                <Aviso tipo="atencao" className="mt-2">
                  {duplicados} registro(s) com &quot;Chave duplicada&quot;.{" "}
                  {lote.seExistir === "erro"
                    ? "Em Opções de envio está \"enviar POST mesmo assim\": troque para \"pular\" ou \"alterar\"."
                    : lote.campoChave
                      ? `O site consultou pela chave ${lote.campoChave} e não achou o registro, mas o RM tem um igual: ` +
                        "o campo chave não é o da tabela (confira o \"id\" que o GET devolve) ou a duplicidade é num " +
                        "índice único (outro campo, ou um item das tabelas filhas, já existe nesta base)."
                      : "Informe o campo chave para o site conferir antes se o registro já existe."}
                </Aviso>
              )}
              {faltando.length > 0 && (
                <Aviso tipo="atencao" className="mt-2">
                  <p>
                    Esta base exige campo(s) que os registros não trazem, ou recusou o valor que veio. Informe um valor
                    aceito por ela; ele entra nos registros selecionados:
                  </p>
                  <div className="mt-2 grid gap-3">
                    {faltando.map(({ campo: c, n, modo }) => {
                      const vb = valoresBase[c];
                      return (
                        <div key={c} className="grid gap-1">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="font-mono">{c}</span>
                            <span className="text-muted">
                              ({n} com erro: {modo === "invalido" ? "valor inválido" : "faltou o campo"})
                            </span>
                            <input
                              value={valoresFaltando[c] ?? ""}
                              onChange={(e) => setValoresFaltando((v) => ({ ...v, [c]: e.target.value }))}
                              placeholder="valor"
                              className={`${campo} w-32 py-1 font-mono text-xs`}
                            />
                            <button
                              type="button"
                              onClick={() => preencherFaltando(c, modo)}
                              disabled={!(valoresFaltando[c] ?? "").trim()}
                              className={botaoSec}
                            >
                              {modo === "invalido" ? "Trocar nos selecionados" : "Preencher nos que não têm"}
                            </button>
                            <button type="button" onClick={() => verValoresDaBase(c)} disabled={ocupado} className={botaoSec}>
                              Ver valores desta base
                            </button>
                          </div>
                          {typeof vb === "string" && <p className="text-muted">{vb}</p>}
                          {Array.isArray(vb) && (
                            <div className="flex flex-wrap items-center gap-1">
                              <span className="text-muted">Usados em {base || "nesta base"}:</span>
                              {vb.slice(0, 12).map(({ valor, total }) => (
                                <button
                                  key={valor}
                                  type="button"
                                  onClick={() => setValoresFaltando((v) => ({ ...v, [c]: valor }))}
                                  className="rounded border border-line bg-paper px-2 py-0.5 font-mono hover:border-brand"
                                  title={`${total} registro(s) com esse valor`}
                                >
                                  {valor} <span className="text-muted">×{total}</span>
                                </button>
                              ))}
                            </div>
                          )}
                        </div>
                      );
                    })}
                  </div>
                  {preenchido && <p className="mt-2">{preenchido}</p>}
                </Aviso>
              )}
              {!lote.interrompido && selecionados.size > 0 && lote.sucesso > 0 && (
                <p className="mt-2 text-xs text-muted">
                  Os enviados com sucesso saíram da seleção: o próximo clique manda os outros {selecionados.size}.
                </p>
              )}
              <div className="mt-3 max-h-80 overflow-auto rounded-lg border border-line">
                <table className="w-full text-left text-xs">
                  <thead className="sticky top-0 bg-paper text-muted">
                    <tr>
                      <th className="px-3 py-2">#</th>
                      <th className="px-3 py-2">Registro</th>
                      <th className="px-3 py-2">HTTP</th>
                      <th className="px-3 py-2">Resultado</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-line">
                    {lote.itens.map((it) => (
                      <tr key={it.indice}>
                        <td className="px-3 py-2 font-mono">{it.indice}</td>
                        <td className="px-3 py-2 font-mono">
                          {it.chave ?? (chaveDoRegistro(registros[it.indice - 1] ?? {}, campoChave) || "—")}
                        </td>
                        <td className="px-3 py-2 font-mono">{it.status ?? "—"}</td>
                        <td className={`px-3 py-2 ${it.ok ? "text-emerald-700 dark:text-emerald-300" : "text-red-700 dark:text-red-300"}`}>
                          {it.ok
                            ? ACAO[it.acao ?? ""] ?? "OK"
                            : [it.erro, it.como_corrigir, mensagemDoRm(it.resposta), it.dica].filter(Boolean).join(" — ")}
                          {!it.ok && it.resposta !== undefined && it.resposta !== null && (
                            <details className="mt-1 text-ink">
                              <summary className="cursor-pointer text-[11px] text-muted">ver resposta do RM</summary>
                              <pre className="mt-1 max-h-48 overflow-auto whitespace-pre-wrap break-all rounded bg-paper p-2 font-mono text-[11px]">
                                {(typeof it.resposta === "string" ? it.resposta : JSON.stringify(
                                  it.resposta,
                                  (k, v) => (campoSenha && k.toUpperCase() === campoSenha.toUpperCase() ? "••••••" : v),
                                  2
                                )).slice(0, 5000)}
                              </pre>
                            </details>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </Secao>
      )}
    </div>
  );
}
