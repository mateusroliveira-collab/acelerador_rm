"use client";

import { useEffect, useMemo, useState } from "react";
import { Aviso, PaginaFerramenta, Secao, estilo } from "../components/ui";
import { baixarBlob } from "../lib/download";
import { PostmanRm } from "../components/PostmanRm";
import { Registro, extrairRegistros } from "../lib/registros";

type Campo = {
  nome: string;
  rotulo: string;
  tipo: "texto" | "email" | "inteiro" | "booleano" | "data";
  obrigatorio: boolean;
  padrao: string | number | boolean | null;
  ajuda: string;
  aba: string;
  opcoes?: string[] | null;
  /** Senha: input de senha e valor mascarado na prévia. */
  sensivel?: boolean;
  /** Só na inclusão (ex.: SENHA): some do formulário numa alteração. */
  so_inclusao?: boolean;
};

/** Esconde o valor das chaves de senha num JSON para exibir na tela (o arquivo baixado leva o valor). */
function mascararSenhasNoTexto(texto: string, campos: string[]): string {
  return campos.reduce(
    (t, nome) => t.replace(new RegExp(`("${nome}"\\s*:\\s*)"(?:[^"\\\\]|\\\\.)*"`, "g"), '$1"••••••"'),
    texto,
  );
}
type Modulo = {
  chave: string;
  nome: string;
  dataserver: string;
  campo_chave?: string | null;
  descricao: string;
  operacoes: string[];
  campos: Campo[];
  nao_validado: string[];
  campos_nao_enviar?: string[];
  campo_senha?: string | null;
  padroes_inclusao?: Record<string, string | number | boolean | null>;
  planilha_modelo_url?: string | null;
  planilha_modelo_xlsx_url?: string | null;
};
type Valores = Record<string, string | boolean>;
type Resultado = {
  json: string; // formato do GET do RM (messages, length, data)
  json_envio: string; // corpo do POST/PUT: só o registro, só campos preenchidos
  nome_arquivo_envio: string;
  nome_arquivo: string;
  instrucoes: string[];
  avisos: string[];
};

function hojeISO() {
  const d = new Date();
  const mes = String(d.getMonth() + 1).padStart(2, "0");
  const dia = String(d.getDate()).padStart(2, "0");
  return `${d.getFullYear()}-${mes}-${dia}`;
}

function paraRegistros(json: string | undefined): Registro[] {
  try {
    return json ? extrairRegistros(JSON.parse(json)) : [];
  } catch {
    return [];
  }
}

function valoresIniciais(modulo: Modulo): Valores {
  const v: Valores = {};
  for (const c of modulo.campos) {
    if (c.tipo === "booleano") v[c.nome] = Boolean(c.padrao);
    else if (c.tipo === "data" && c.nome === "DATAINICIO") v[c.nome] = hojeISO();
    else v[c.nome] = c.padrao != null ? String(c.padrao) : "";
  }
  return v;
}

type LinhaLote = {
  linha: number;
  chave: string | null;
  valido: boolean;
  erros: { campo: string; mensagem: string }[];
  avisos: string[];
};
type ResultadoLote = {
  total: number;
  validos: number;
  invalidos: number;
  avisos_gerais: string[];
  linhas: LinhaLote[];
  registros?: Record<string, unknown>[]; // corpo de cada envio (só campos preenchidos)
  jsonl?: string;
  json?: string; // formato do GET do RM (messages, length, data)
  nome_arquivo?: string;
  xml?: string;
  nome_arquivo_xml?: string;
  anotado_b64?: string;
  nome_arquivo_anotado?: string;
  instrucoes?: string[];
};

const OPERACAO_ROTULO: Record<string, string> = {
  incluir: "Incluir usuário novo",
  alterar: "Alterar usuário existente",
};

export default function GeradorDataServerPage() {
  const [modulos, setModulos] = useState<Modulo[]>([]);
  // Código do cliente (opcional): aplica a configuração dele (ex.: lista de códigos de acesso).
  const [cliente, setCliente] = useState("");
  const [chave, setChave] = useState<string | null>(null);
  const [operacao, setOperacao] = useState("incluir");
  const [valores, setValores] = useState<Valores>({});
  const [errosCampo, setErrosCampo] = useState<Record<string, string>>({});
  const [erro, setErro] = useState<string | null>(null);
  const [gerando, setGerando] = useState(false);
  const [resultado, setResultado] = useState<Resultado | null>(null);
  const [copiado, setCopiado] = useState(false);

  // Modo lote (planilha)
  const [modo, setModo] = useState<"formulario" | "lote">("lote");
  const [textoLote, setTextoLote] = useState("");
  const [arquivoXlsx, setArquivoXlsx] = useState<File | null>(null);
  const [nomeArquivoLote, setNomeArquivoLote] = useState<string | null>(null);
  const [lote, setLote] = useState<ResultadoLote | null>(null);
  const [processandoLote, setProcessandoLote] = useState(false);
  const [relatorioCopiado, setRelatorioCopiado] = useState(false);
  const [linkClienteCopiado, setLinkClienteCopiado] = useState(false);

  const modulo = modulos.find((m) => m.chave === chave) ?? null;

  // Registros válidos no formato do GET, para o envio ao RM (memorizado: o envio
  // reinicia quando a lista muda). O PostmanRm limpa cada um antes de enviar
  // (tira id, null, credenciais e campos do RM).
  const registrosLote = useMemo<Registro[]>(() => paraRegistros(lote?.json), [lote]);
  const registrosFormulario = useMemo<Registro[]>(() => paraRegistros(resultado?.json), [resultado]);

  function carregarModulos(codigoCliente: string, manterSelecao: boolean) {
    const q = codigoCliente.trim() ? `?cliente=${encodeURIComponent(codigoCliente.trim())}` : "";
    fetch(`/api/v1/dataserver/modulos${q}`)
      .then((r) => {
        if (!r.ok) throw new Error();
        return r.json();
      })
      .then((dados: Modulo[]) => {
        if (!Array.isArray(dados)) throw new Error();
        setModulos(dados);
        if (!manterSelecao && dados.length > 0) {
          setChave(dados[0].chave);
          setValores(valoresIniciais(dados[0]));
        }
      })
      .catch(() => setErro("Não foi possível carregar os módulos do gerador."));
  }

  useEffect(() => {
    carregarModulos("", false);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function trocarModulo(nova: string) {
    const m = modulos.find((x) => x.chave === nova);
    if (!m) return;
    setChave(nova);
    setOperacao(m.operacoes[0]);
    setValores(valoresIniciais(m));
    setErrosCampo({});
    setResultado(null);
    setErro(null);
  }

  function alterar(nome: string, valor: string | boolean) {
    setValores((v) => ({ ...v, [nome]: valor }));
    setResultado(null); // a prévia antiga não vale mais
    setErrosCampo((e) => {
      if (!e[nome]) return e;
      const { [nome]: _removido, ...resto } = e;
      return resto;
    });
  }

  async function gerar() {
    if (!modulo) return;
    setGerando(true);
    setErro(null);
    setErrosCampo({});
    setResultado(null);
    try {
      const resposta = await fetch(`/api/v1/dataserver/${modulo.chave}/gerar`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ operacao, valores, cliente: cliente.trim() || null }),
      });
      const dados = await resposta.json().catch(() => null);
      if (resposta.status === 422 && dados?.detail?.erros) {
        const porCampo: Record<string, string> = {};
        for (const e of dados.detail.erros as { campo: string; mensagem: string }[]) {
          porCampo[e.campo] = e.mensagem;
        }
        setErrosCampo(porCampo);
        setErro("Corrija os campos destacados e gere novamente.");
        return;
      }
      if (!resposta.ok) throw new Error();
      setResultado(dados);
    } catch {
      setErro("Não foi possível gerar o arquivo.");
    } finally {
      setGerando(false);
    }
  }

  async function lerArquivoLote(arquivo: File | null) {
    if (!arquivo) return;
    setErro(null);
    setLote(null);
    try {
      if (arquivo.name.toLowerCase().endsWith(".xlsx")) {
        setArquivoXlsx(arquivo);
        setTextoLote("");
      } else {
        setArquivoXlsx(null);
        setTextoLote(await arquivo.text());
      }
      setNomeArquivoLote(arquivo.name);
    } catch {
      setErro("Não foi possível ler o arquivo.");
    }
  }

  async function validarLote() {
    if (!modulo) return;
    setProcessandoLote(true);
    setErro(null);
    setLote(null);
    try {
      let resposta: Response;
      if (arquivoXlsx) {
        const form = new FormData();
        form.append("arquivo", arquivoXlsx);
        const q = new URLSearchParams({ operacao });
        if (cliente.trim()) q.set("cliente", cliente.trim());
        resposta = await fetch(`/api/v1/dataserver/${modulo.chave}/lote-xlsx?${q}`, {
          method: "POST",
          body: form,
        });
      } else {
        resposta = await fetch(`/api/v1/dataserver/${modulo.chave}/lote`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ operacao, texto: textoLote, cliente: cliente.trim() || null }),
        });
      }
      const dados = await resposta.json().catch(() => null);
      if (!resposta.ok) {
        throw new Error(
          typeof dados?.detail === "string" ? dados.detail : "Não foi possível processar o lote."
        );
      }
      setLote(dados);
    } catch (e) {
      setErro(e instanceof Error && e.message ? e.message : "Não foi possível processar o lote.");
    } finally {
      setProcessandoLote(false);
    }
  }

  async function baixarModeloXlsx() {
    if (!modulo) return;
    try {
      const q = cliente.trim() ? `?cliente=${encodeURIComponent(cliente.trim())}` : "";
      const resposta = await fetch(`/api/v1/dataserver/${modulo.chave}/modelo-xlsx${q}`);
      if (!resposta.ok) throw new Error();
      baixarBlob(await resposta.blob(), `${modulo.dataserver}_modelo.xlsx`);
    } catch {
      setErro("Não foi possível baixar o modelo Excel.");
    }
  }

  function baixarPlanilhaMarcada() {
    if (!lote?.anotado_b64) return;
    const bin = atob(lote.anotado_b64);
    const bytes = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    baixarBlob(
      new Blob([bytes], { type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" }),
      lote.nome_arquivo_anotado ?? "planilha_com_erros.xlsx"
    );
  }

  async function baixarModelo() {
    if (!modulo) return;
    try {
      const resposta = await fetch(`/api/v1/dataserver/${modulo.chave}/modelo-csv`);
      if (!resposta.ok) throw new Error();
      baixarBlob(await resposta.blob(), `${modulo.dataserver}_modelo.csv`);
    } catch {
      setErro("Não foi possível baixar o modelo.");
    }
  }

  // Relatório de erros pra devolver ao cliente corrigir a planilha.
  function textoRelatorio(): string {
    if (!lote) return "";
    return lote.linhas
      .filter((l) => !l.valido)
      .map((l) => `Linha ${l.linha}${l.chave ? ` (${l.chave})` : ""}: ${l.erros.map((e) => e.mensagem).join(" · ")}`)
      .join("\n");
  }

  // Endereço da página pública que o analista manda ao cliente.
  async function copiarLinkCliente() {
    try {
      await navigator.clipboard.writeText(`${window.location.origin}/planilha-modelo`);
      setLinkClienteCopiado(true);
      setTimeout(() => setLinkClienteCopiado(false), 1500);
    } catch {
      setErro("Não foi possível copiar o link.");
    }
  }

  async function copiarRelatorio() {
    try {
      await navigator.clipboard.writeText(textoRelatorio());
      setRelatorioCopiado(true);
      setTimeout(() => setRelatorioCopiado(false), 1500);
    } catch {
      setErro("Não foi possível copiar -- use o botão de baixar o relatório.");
    }
  }

  function baixarRelatorioCsv() {
    if (!lote) return;
    const aspas = (v: string) => `"${v.replace(/"/g, '""')}"`;
    const linhas = lote.linhas
      .filter((l) => !l.valido)
      .map((l) => [String(l.linha), l.chave ?? "", l.erros.map((e) => e.mensagem).join(" | ")].map(aspas).join(";"));
    const csv = "\ufeff" + ["Linha;Usuário;Problemas", ...linhas].join("\r\n") + "\r\n";
    baixarBlob(new Blob([csv], { type: "text/csv;charset=utf-8" }), "relatorio_de_erros.csv");
  }

  function baixarLote(formato: "jsonl" | "json" | "xml") {
    if (!lote?.jsonl || !lote.json || !lote.nome_arquivo) return;
    if (formato === "xml") {
      if (!lote.xml) return;
      baixarBlob(
        new Blob([lote.xml], { type: "application/xml;charset=utf-8" }),
        lote.nome_arquivo_xml ?? "lote.xml"
      );
      return;
    }
    const conteudo = formato === "jsonl" ? lote.jsonl : lote.json;
    const nome = formato === "jsonl" ? lote.nome_arquivo : lote.nome_arquivo.replace(/\.jsonl$/, ".json");
    baixarBlob(new Blob([conteudo], { type: "application/json;charset=utf-8" }), nome);
  }

  function baixar(qual: "get" | "envio") {
    if (!resultado) return;
    const envio = qual === "envio";
    baixarBlob(
      new Blob([envio ? resultado.json_envio : resultado.json], { type: "application/json;charset=utf-8" }),
      envio ? resultado.nome_arquivo_envio : resultado.nome_arquivo
    );
  }

  async function copiar() {
    if (!resultado) return;
    try {
      await navigator.clipboard.writeText(resultado.json);
      setCopiado(true);
      setTimeout(() => setCopiado(false), 1500);
    } catch {
      setErro("Não foi possível copiar -- use o botão Baixar.");
    }
  }

  const camposDoForm = modulo ? modulo.campos.filter((c) => !(c.so_inclusao && operacao !== "incluir")) : [];
  const abas = Array.from(new Set(camposDoForm.map((c) => c.aba)));
  const camposSensiveis = modulo ? modulo.campos.filter((c) => c.sensivel).map((c) => c.nome) : [];
  const linkCliente = typeof window !== "undefined" ? `${window.location.origin}/planilha-modelo` : "/planilha-modelo";
  const { campo, rotulo, botao, botaoSecundario } = estilo;

  return (
    <PaginaFerramenta
      titulo="Cadastro da GUSUARIO"
      selo="usa o conector"
      descricao={
        <>
          Valide a planilha do cliente (ou preencha o formulário), confira o JSON no formato do GET e envie os usuários
          ao RM com um clique, pelo conector na sua máquina. Nada do que você digita é guardado.
        </>
      }
    >
      {/* ---------------------------------------------------------- Configuração */}
      <Secao>
        {modulos.length > 1 && (
          <div className="mb-4 flex flex-wrap gap-2">
            {modulos.map((m) => (
              <button
                key={m.chave}
                onClick={() => trocarModulo(m.chave)}
                className={`rounded-lg border px-4 py-2 text-left text-sm transition ${
                  chave === m.chave ? "border-brand bg-brand text-white" : "border-line bg-paper text-ink hover:border-brand"
                }`}
              >
                <span className="block font-bold">{m.nome}</span>
                <span className="font-mono text-xs opacity-70">{m.dataserver}</span>
              </button>
            ))}
          </div>
        )}
        {modulo ? (
          <div className="flex flex-wrap items-end gap-x-6 gap-y-4">
            <div>
              <p className={rotulo}>Operação</p>
              <div className="mt-1 inline-flex rounded-lg border border-line bg-paper p-0.5">
                {modulo.operacoes.map((op) => (
                  <button
                    key={op}
                    onClick={() => {
                      setOperacao(op);
                      setResultado(null);
                    }}
                    className={`rounded-md px-3 py-1.5 text-sm transition ${
                      operacao === op ? "bg-brand font-semibold text-white shadow-sm" : "text-muted hover:text-ink"
                    }`}
                  >
                    {OPERACAO_ROTULO[op] ?? op}
                  </button>
                ))}
              </div>
            </div>
            <div>
              <p className={rotulo}>Como informar os usuários</p>
              <div className="mt-1 inline-flex rounded-lg border border-line bg-paper p-0.5">
                {(["lote", "formulario"] as const).map((m) => (
                  <button
                    key={m}
                    onClick={() => {
                      setModo(m);
                      setErro(null);
                    }}
                    className={`rounded-md px-3 py-1.5 text-sm transition ${
                      modo === m ? "bg-brand font-semibold text-white shadow-sm" : "text-muted hover:text-ink"
                    }`}
                  >
                    {m === "formulario" ? "Um por vez (formulário)" : "Em lote (planilha)"}
                  </button>
                ))}
              </div>
            </div>
            <label className="flex flex-col gap-1">
              <span className={rotulo} title="Se o cliente tiver configuração cadastrada, o Código de Acesso vira uma lista com os valores dele.">
                Cliente (opcional)
              </span>
              <input
                type="text"
                value={cliente}
                onChange={(e) => {
                  setCliente(e.target.value);
                  setResultado(null);
                }}
                onBlur={() => carregarModulos(cliente, true)}
                placeholder="código do cliente"
                className={`${campo} w-48`}
              />
            </label>
            {modulo.nao_validado.length > 0 && (
              <details className="basis-full text-xs text-muted">
                <summary className="cursor-pointer">Pontos do schema ainda não confirmados contra o RM</summary>
                <ul className="mt-2 list-disc space-y-1 pl-5">
                  {modulo.nao_validado.map((t) => (
                    <li key={t}>{t}</li>
                  ))}
                </ul>
              </details>
            )}
          </div>
        ) : (
          <p className="text-sm text-muted">Carregando...</p>
        )}
      </Secao>

      {erro && (
        <Aviso tipo="erro" className="mt-4 text-sm">
          {erro}
        </Aviso>
      )}

      {/* ---------------------------------------------------------- Em lote */}
      {modulo && modo === "lote" && (
        <div className="mt-4 space-y-4">
          <Secao
            numero={1}
            titulo="Planilha para o cliente"
            descricao="Baixe o modelo (ou mande o link) para o cliente preencher. Com o campo Cliente preenchido, o modelo já vem com os códigos de acesso dele."
          >
            <div className="flex flex-wrap items-center gap-2">
              <button onClick={baixarModeloXlsx} className={botao}>
                Baixar modelo Excel (.xlsx)
              </button>
              <button onClick={baixarModelo} className={botaoSecundario}>
                Modelo CSV
              </button>
              {modulo.planilha_modelo_url && (
                <a href={modulo.planilha_modelo_url} target="_blank" rel="noopener noreferrer" className={botaoSecundario}>
                  Abrir no Google Sheets
                </a>
              )}
            </div>
            <div className="mt-3 flex flex-wrap items-center gap-2 rounded-lg border border-line bg-paper px-3 py-2 text-xs">
              <span className="text-muted">Página para o cliente baixar sozinho:</span>
              <code className="text-ink">{linkCliente}</code>
              <button onClick={copiarLinkCliente} className={`${botaoSecundario} ml-auto`}>
                {linkClienteCopiado ? "Link copiado!" : "Copiar link"}
              </button>
            </div>
            <p className="mt-2 text-[11px] text-muted">
              Sem cliente cadastrado, a aba &quot;Listas&quot; vem com códigos de exemplo: troque antes de enviar (Revisão
              &gt; Desproteger planilha, sem senha).
            </p>
          </Secao>

          <Secao
            numero={2}
            titulo="Validar a planilha preenchida"
            descricao="Até 500 linhas. Cabeçalho com os nomes do RM (CODUSUARIO, NOME, CODACESSO...); sim/não como o RM grava (1/0, T/F); datas DD/MM/AAAA."
          >
            <label
              onDragOver={(e) => e.preventDefault()}
              onDrop={(e) => {
                e.preventDefault();
                lerArquivoLote(e.dataTransfer.files?.[0] ?? null);
              }}
              className="flex cursor-pointer flex-col items-center gap-1 rounded-xl border-2 border-dashed border-line bg-paper px-4 py-6 text-center transition hover:border-brand"
            >
              <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" className="text-muted">
                <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4M17 8l-5-5-5 5M12 3v12" />
              </svg>
              <span className="text-sm font-medium text-ink">{nomeArquivoLote ?? "Arraste a planilha aqui ou clique para escolher"}</span>
              <span className="text-xs text-muted">.xlsx ou CSV</span>
              <input
                type="file"
                accept=".xlsx,.csv,.txt,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                className="hidden"
                onChange={(e) => lerArquivoLote(e.target.files?.[0] ?? null)}
              />
            </label>
            <details className="mt-3" open={!!textoLote}>
              <summary className="cursor-pointer text-xs text-muted">ou cole as linhas copiadas do Excel</summary>
              <textarea
                value={textoLote}
                onChange={(e) => {
                  setTextoLote(e.target.value);
                  setArquivoXlsx(null);
                  setNomeArquivoLote(null);
                  setLote(null);
                }}
                rows={6}
                placeholder={"CODUSUARIO;NOME;CODACESSO;STATUS;DATAINICIO\nana.teste;Ana Teste;Acesso01;1;18/11/2026"}
                className={`${campo} mt-2 font-mono text-xs`}
              />
            </details>
            <button onClick={validarLote} disabled={(!textoLote.trim() && !arquivoXlsx) || processandoLote} className={`${botao} mt-3`}>
              {processandoLote ? "Validando..." : "Validar"}
            </button>

            {lote && (
              <div className="mt-5 border-t border-line pt-5">
                <div className="grid gap-2 sm:grid-cols-3">
                  {[
                    ["Linhas", lote.total, "text-ink"],
                    ["Válidas", lote.validos, "text-emerald-700 dark:text-emerald-300"],
                    ["Com erro (ficam de fora)", lote.invalidos, lote.invalidos ? "text-red-700 dark:text-red-300" : "text-muted"],
                  ].map(([t, v, cor]) => (
                    <div key={t as string} className="rounded-lg border border-line bg-paper p-3">
                      <p className="text-[11px] text-muted">{t}</p>
                      <p className={`font-display text-2xl font-bold ${cor}`}>{v}</p>
                    </div>
                  ))}
                </div>
                {lote.avisos_gerais.length > 0 && (
                  <Aviso tipo="atencao" className="mt-3">
                    <ul className="list-disc space-y-1 pl-4">
                      {lote.avisos_gerais.map((a) => (
                        <li key={a}>{a}</li>
                      ))}
                    </ul>
                  </Aviso>
                )}

                {lote.invalidos > 0 && (
                  <>
                    <div className="mt-3 flex flex-wrap gap-2">
                      {lote.anotado_b64 && (
                        <button onClick={baixarPlanilhaMarcada} className={botao}>
                          Baixar planilha marcada com os erros
                        </button>
                      )}
                      <button onClick={copiarRelatorio} className={botaoSecundario}>
                        {relatorioCopiado ? "Relatório copiado!" : "Copiar relatório de erros"}
                      </button>
                      <button onClick={baixarRelatorioCsv} className={botaoSecundario}>
                        Baixar relatório (CSV)
                      </button>
                    </div>
                    <div className="mt-3 max-h-72 overflow-auto rounded-lg border border-line">
                      <table className="w-full text-left text-xs">
                        <thead className="sticky top-0 bg-paper text-muted">
                          <tr>
                            <th className="px-3 py-2">Linha</th>
                            <th className="px-3 py-2">Usuário</th>
                            <th className="px-3 py-2">Problemas</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-line">
                          {lote.linhas
                            .filter((l) => !l.valido)
                            .slice(0, 200)
                            .map((l) => (
                              <tr key={l.linha}>
                                <td className="px-3 py-2 font-mono">{l.linha}</td>
                                <td className="px-3 py-2 font-mono">{l.chave ?? "—"}</td>
                                <td className="px-3 py-2 text-red-700 dark:text-red-300">{l.erros.map((e) => e.mensagem).join(" · ")}</td>
                              </tr>
                            ))}
                        </tbody>
                      </table>
                    </div>
                  </>
                )}

                {lote.jsonl && (
                  <div className="mt-4 flex flex-wrap gap-2">
                    <span className="self-center text-xs text-muted">Arquivos:</span>
                    <button
                      onClick={() => baixarLote("json")}
                      title="Mesmo formato do GET do RM: messages, length e data, com todos os campos"
                      className={botaoSecundario}
                    >
                      JSON (formato do GET)
                    </button>
                    <button onClick={() => baixarLote("jsonl")} className={botaoSecundario}>
                      JSONL (script)
                    </button>
                    {lote.xml && (
                      <button onClick={() => baixarLote("xml")} title="Formato inferido do padrão do RM: valide em homologação" className={botaoSecundario}>
                        XML (a validar)
                      </button>
                    )}
                  </div>
                )}
              </div>
            )}
          </Secao>

          {lote?.jsonl && registrosLote.length > 0 && (
            <Secao
              numero={3}
              titulo="Enviar ao RM"
              destaque
              descricao={`${registrosLote.length} usuário(s) válido(s) já no corpo, no formato do GET. Cada um vai numa chamada, sem id, sem campos vazios e sem credenciais; quem já existir é pulado (ou alterado, em Opções de envio). Comece pelo teste com o primeiro.`}
            >
              <EnvioAoRm modulo={modulo} operacao={operacao} registros={registrosLote} />
              <details className="mt-4 text-xs text-muted">
                <summary className="cursor-pointer font-medium text-ink">Ou envie pelo script (sem o conector)</summary>
                <ol className="mt-2 list-decimal space-y-2 pl-5">
                  {(lote.instrucoes ?? []).map((i) => {
                    const [primeira, ...resto] = i.split("\n");
                    return (
                      <li key={i} className="break-words">
                        {primeira}
                        {resto.length > 0 && (
                          <pre className="mt-1 overflow-auto rounded-lg border border-line bg-paper p-2 font-mono text-[11px] text-ink">
                            {resto.join("\n")}
                          </pre>
                        )}
                      </li>
                    );
                  })}
                </ol>
              </details>
            </Secao>
          )}
        </div>
      )}

      {/* ---------------------------------------------------------- Formulário */}
      {modulo && modo === "formulario" && (
        <div className="mt-4 space-y-4">
          {abas.map((aba) => (
            <Secao key={aba} titulo={aba}>
              <div className="grid gap-4 sm:grid-cols-2">
                {camposDoForm
                  .filter((c) => c.aba === aba)
                  .map((c) => {
                    const id = `campo-${c.nome}`;
                    const msg = errosCampo[c.nome];
                    const borda = msg ? "border-red-400" : "";
                    return (
                      <div key={c.nome} className={c.tipo === "booleano" ? "flex items-end" : ""}>
                        {c.tipo === "booleano" ? (
                          <label htmlFor={id} className="flex cursor-pointer items-center gap-2 text-sm text-ink">
                            <input id={id} type="checkbox" checked={Boolean(valores[c.nome])} onChange={(e) => alterar(c.nome, e.target.checked)} />
                            <span className={c.obrigatorio ? "font-semibold" : ""}>{c.rotulo}</span>
                            <span className="font-mono text-[11px] text-muted">{c.nome}</span>
                          </label>
                        ) : (
                          <>
                            <label htmlFor={id} className={`block text-sm text-ink ${c.obrigatorio ? "font-semibold" : ""}`}>
                              {c.rotulo}
                              {c.obrigatorio && <span className="text-action"> *</span>}{" "}
                              <span className="font-mono text-[11px] font-normal text-muted">{c.nome}</span>
                            </label>
                            {c.opcoes && c.opcoes.length > 0 ? (
                              <select id={id} value={String(valores[c.nome] ?? "")} onChange={(e) => alterar(c.nome, e.target.value)} className={`${campo} mt-1 ${borda}`}>
                                <option value="">Selecione...</option>
                                {c.opcoes.map((o) => (
                                  <option key={o} value={o}>
                                    {o}
                                  </option>
                                ))}
                              </select>
                            ) : (
                              <input
                                id={id}
                                type={
                                  c.sensivel
                                    ? "password"
                                    : c.tipo === "data"
                                      ? "date"
                                      : c.tipo === "inteiro"
                                        ? "number"
                                        : c.tipo === "email"
                                          ? "email"
                                          : "text"
                                }
                                autoComplete={c.sensivel ? "new-password" : undefined}
                                min={c.tipo === "inteiro" ? 0 : undefined}
                                value={String(valores[c.nome] ?? "")}
                                onChange={(e) => alterar(c.nome, e.target.value)}
                                className={`${campo} mt-1 ${borda}`}
                              />
                            )}
                          </>
                        )}
                        {c.ajuda && !msg && <p className="mt-1 text-xs text-muted">{c.ajuda}</p>}
                        {msg && <p className="mt-1 text-xs text-red-600 dark:text-red-300">{msg}</p>}
                      </div>
                    );
                  })}
              </div>
            </Secao>
          ))}
          <div className="flex flex-wrap items-center gap-3">
            <button onClick={gerar} disabled={gerando} className={botao}>
              {gerando ? "Gerando..." : "Validar e gerar prévia"}
            </button>
            <p className="text-xs text-muted">
              <span className="text-action">*</span> obrigatório (igual à tela do RM).
            </p>
          </div>

          {resultado && (
            <Secao titulo={`Prévia — ${resultado.nome_arquivo}`} descricao="Mesmo formato do GET do RM (messages, length, data).">
              {resultado.avisos.length > 0 && (
                <Aviso tipo="atencao" className="mb-3">
                  <ul className="list-disc space-y-1 pl-4">
                    {resultado.avisos.map((a) => (
                      <li key={a}>{a}</li>
                    ))}
                  </ul>
                </Aviso>
              )}
              <pre className="max-h-80 overflow-auto rounded-lg border border-line bg-paper p-3 font-mono text-xs text-ink">
                {mascararSenhasNoTexto(resultado.json, camposSensiveis)}
              </pre>
              <div className="mt-3 flex flex-wrap gap-2">
                <button onClick={() => baixar("get")} className={botaoSecundario}>
                  Baixar JSON (formato do GET)
                </button>
                <button onClick={copiar} className={botaoSecundario}>
                  {copiado ? "Copiado!" : "Copiar"}
                </button>
                <button onClick={() => baixar("envio")} title="Só o registro, só com os campos preenchidos: é o que vai no POST/PUT" className={botaoSecundario}>
                  Baixar corpo do envio (POST/PUT)
                </button>
              </div>
              <details className="mt-3 text-xs text-muted">
                <summary className="cursor-pointer">Ou envie por fora (curl, SOAP UI, Postman)</summary>
                <ol className="mt-2 list-decimal space-y-1 pl-5">
                  {resultado.instrucoes.map((i) => (
                    <li key={i} className="break-words">
                      {i}
                    </li>
                  ))}
                </ol>
              </details>
            </Secao>
          )}

          {resultado && registrosFormulario.length > 0 && (
            <Secao titulo="Enviar ao RM" destaque descricao="O usuário já está no corpo. Conecte, informe usuário e senha do RM e envie.">
              <EnvioAoRm modulo={modulo} operacao={operacao} registros={registrosFormulario} />
            </Secao>
          )}
        </div>
      )}
    </PaginaFerramenta>
  );
}

/** Envio ao RM pelo conector: o "Postman facilitado" já com os usuários no corpo. */
function EnvioAoRm({ modulo, operacao, registros }: { modulo: Modulo; operacao: string; registros: Registro[] }) {
  return (
    <PostmanRm
      dataserverPadrao={modulo.dataserver}
      dataserverFixo
      campoChavePadrao={modulo.campo_chave ?? ""}
      camposNaoEnviar={modulo.campos_nao_enviar ?? []}
      campoSenha={modulo.campo_senha ?? undefined}
      padroesInclusao={modulo.padroes_inclusao}
      registrosIniciais={registros}
      metodoInicial={operacao === "alterar" ? "PUT" : "POST"}
      nomeArquivo={`${modulo.dataserver}_${operacao}`}
      numerar={false}
    />
  );
}
