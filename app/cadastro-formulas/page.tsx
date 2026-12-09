"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { FiltroModulos } from "../components/modulos";
import { AreaArquivos, Aviso, BarraProgresso, PaginaFerramenta, Secao, Selo, erroDaApi, estilo } from "../components/ui";
import { baixarBlob } from "../lib/download";
import { MODULOS, POR_CHAVE, ehModulo, gravarModuloNaUrl, moduloDaUrl, nomeDoModulo } from "../lib/modulos";

type Formula = {
  id: number;
  codcoligada: number | null;
  aplicacao: string;
  sistema: string;
  codigo: string;
  titulo: string;
  descricao: string;
  modulos: string[];
  dependencias: string[];
  arquivo_origem: string;
  criado_em: string | null;
  versoes: number;
};
type Sistema = { aplicacao: string; sistema: string; total: number };
type Detalhe = { texto: string; dependencias: string[] };
type ResultadoEnvio = {
  arquivo: string;
  adicionadas?: { codigo: string; titulo: string }[];
  repetidas?: { codigo: string }[];
  erro?: string;
};

const EXTENSAO = ".TotvsFormula";

function dataCurta(iso: string | null) {
  if (!iso) return "";
  const d = new Date(iso.endsWith("Z") ? iso : `${iso}Z`);
  return Number.isNaN(d.getTime()) ? "" : d.toLocaleDateString("pt-BR");
}

export default function CadastroFormulasPage() {
  // Envio
  const [fila, setFila] = useState<File[]>([]);
  const [recusados, setRecusados] = useState<string[]>([]);
  const [enviando, setEnviando] = useState<{ feitos: number; total: number } | null>(null);
  const [resultados, setResultados] = useState<ResultadoEnvio[]>([]);
  const [moduloEnvio, setModuloEnvio] = useState("");

  // Biblioteca
  const [modulo, setModulo] = useState("");
  const [contModulos, setContModulos] = useState<Record<string, number>>({});
  const [pronto, setPronto] = useState(false);
  const [editando, setEditando] = useState<number | null>(null);
  const [edicao, setEdicao] = useState<{ descricao: string; modulos: string[] } | null>(null);
  const [salvando, setSalvando] = useState(false);
  const [busca, setBusca] = useState("");
  const [noTexto, setNoTexto] = useState(false);
  const [aplicacao, setAplicacao] = useState("");
  const [formulas, setFormulas] = useState<Formula[]>([]);
  const [sistemas, setSistemas] = useState<Sistema[]>([]);
  const [total, setTotal] = useState(0);
  const [totalGeral, setTotalGeral] = useState(0);
  const [carregando, setCarregando] = useState(true);
  const [erro, setErro] = useState<string | null>(null);
  const [selecionadas, setSelecionadas] = useState<Set<number>>(new Set());
  const [aberta, setAberta] = useState<number | null>(null);
  const [detalhes, setDetalhes] = useState<Record<number, Detalhe | null>>({});
  const [baixando, setBaixando] = useState<string | null>(null);
  const [excluindo, setExcluindo] = useState<number | null>(null);
  const idBusca = useRef(0);

  useEffect(() => {
    const m = moduloDaUrl();
    setModulo(m);
    setModuloEnvio(m);
    setPronto(true);
  }, []);

  function escolherModulo(m: string) {
    setModulo(m);
    setAplicacao("");
    if (!fila.length) setModuloEnvio(m);
    gravarModuloNaUrl(m);
  }

  const carregar = useCallback(async () => {
    const id = ++idBusca.current;
    setCarregando(true);
    try {
      const params = new URLSearchParams({ q: busca, aplicacao, modulo, no_texto: String(noTexto) });
      const r = await fetch(`/api/formulas/listar?${params}`);
      if (!r.ok) throw new Error(await erroDaApi(r, "Não foi possível carregar as fórmulas."));
      const dados = await r.json();
      if (id !== idBusca.current) return; // chegou depois de uma busca mais nova
      setFormulas(dados.formulas ?? []);
      setSistemas(dados.sistemas ?? []);
      setTotal(dados.total ?? 0);
      setTotalGeral(dados.total_geral ?? 0);
      setContModulos(dados.modulos ?? {});
      setErro(null);
    } catch (e) {
      if (id === idBusca.current) setErro(e instanceof Error ? e.message : "Não foi possível carregar as fórmulas.");
    } finally {
      if (id === idBusca.current) setCarregando(false);
    }
  }, [busca, aplicacao, modulo, noTexto]);

  useEffect(() => {
    if (!pronto) return;
    const t = setTimeout(carregar, 250);
    return () => clearTimeout(t);
  }, [carregar, pronto]);

  async function enviarTodos() {
    if (!fila.length) return;
    const arquivos = fila;
    setEnviando({ feitos: 0, total: arquivos.length });
    setResultados([]);
    const saida: ResultadoEnvio[] = [];
    // Um arquivo por chamada: a Vercel recusa corpo acima de ~4,5 MB.
    for (const [i, arq] of arquivos.entries()) {
      try {
        const corpo = new FormData();
        corpo.append("arquivo", arq);
        const r = await fetch(`/api/formulas/enviar?${new URLSearchParams({ modulo: moduloEnvio })}`, { method: "POST", body: corpo });
        if (!r.ok) throw new Error(await erroDaApi(r, "Não foi possível enviar."));
        saida.push(await r.json());
      } catch (e) {
        saida.push({ arquivo: arq.name, erro: e instanceof Error ? e.message : "Não foi possível enviar." });
      }
      setResultados([...saida]);
      setEnviando({ feitos: i + 1, total: arquivos.length });
    }
    setEnviando(null);
    setFila([]);
    await carregar();
  }

  async function baixar(ids: number[], rotulo: string) {
    if (!ids.length) return;
    setBaixando(rotulo);
    setErro(null);
    try {
      const r = await fetch(`/api/formulas/baixar?${new URLSearchParams({ ids: ids.join(",") })}`);
      if (!r.ok) throw new Error(await erroDaApi(r, "Não foi possível montar o arquivo."));
      const nome =
        /filename\*=UTF-8''([^;]+)/.exec(r.headers.get("content-disposition") ?? "")?.[1] ?? `formulas${EXTENSAO}`;
      baixarBlob(await r.blob(), decodeURIComponent(nome));
    } catch (e) {
      setErro(e instanceof Error ? e.message : "Não foi possível baixar.");
    } finally {
      setBaixando(null);
    }
  }

  async function alternarDetalhe(f: Formula) {
    if (aberta === f.id) {
      setAberta(null);
      return;
    }
    setAberta(f.id);
    if (detalhes[f.id] !== undefined) return;
    try {
      const r = await fetch(`/api/formulas/${f.id}`);
      if (!r.ok) throw new Error();
      const d = await r.json();
      setDetalhes((x) => ({ ...x, [f.id]: { texto: d.texto, dependencias: d.dependencias } }));
    } catch {
      setDetalhes((x) => ({ ...x, [f.id]: null }));
    }
  }

  async function excluir(f: Formula) {
    if (!window.confirm(`Excluir a fórmula ${f.codigo} - ${f.titulo}?\n\nEla some da biblioteca de todo mundo (a exclusão fica registrada e pode ser desfeita por quem administra o banco).`))
      return;
    setExcluindo(f.id);
    try {
      const r = await fetch(`/api/formulas/${f.id}`, { method: "DELETE" });
      if (!r.ok) throw new Error(await erroDaApi(r, "Não foi possível excluir."));
      setSelecionadas((s) => {
        const n = new Set(s);
        n.delete(f.id);
        return n;
      });
      await carregar();
    } catch (e) {
      setErro(e instanceof Error ? e.message : "Não foi possível excluir.");
    } finally {
      setExcluindo(null);
    }
  }

  function abrirEdicao(f: Formula) {
    if (editando === f.id) {
      setEditando(null);
      return;
    }
    setEditando(f.id);
    setEdicao({ descricao: f.descricao, modulos: f.modulos });
  }

  async function salvarEdicao(f: Formula) {
    if (!edicao) return;
    setSalvando(true);
    setErro(null);
    try {
      const r = await fetch(`/api/formulas/${f.id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(edicao),
      });
      if (!r.ok) throw new Error(await erroDaApi(r, "Não foi possível salvar."));
      setEditando(null);
      await carregar();
    } catch (e) {
      setErro(e instanceof Error ? e.message : "Não foi possível salvar.");
    } finally {
      setSalvando(false);
    }
  }

  function alternarSelecao(id: number) {
    setSelecionadas((s) => {
      const n = new Set(s);
      if (n.has(id)) n.delete(id);
      else n.add(id);
      return n;
    });
  }

  const todasVisiveisMarcadas = formulas.length > 0 && formulas.every((f) => selecionadas.has(f.id));
  const resumoEnvio = useMemo(() => {
    const novas = resultados.reduce((s, r) => s + (r.adicionadas?.length ?? 0), 0);
    const repetidas = resultados.reduce((s, r) => s + (r.repetidas?.length ?? 0), 0);
    return { novas, repetidas, erros: resultados.filter((r) => r.erro).length };
  }, [resultados]);

  return (
    <PaginaFerramenta
      titulo={ehModulo(modulo) ? `Fórmulas TOTVS — ${POR_CHAVE[modulo].nome}` : "Fórmulas TOTVS"}
      selo="biblioteca de fórmulas (.TotvsFormula)"
      voltarPara={ehModulo(modulo) ? { href: `/modulos/${modulo}`, rotulo: POR_CHAVE[modulo].nome } : null}
      descricao={
        <>
          Biblioteca de fórmulas do RM por módulo: suba os arquivos exportados pelo RM (um ou vários), encontre cada fórmula
          pelo <strong>código</strong>, <strong>título</strong> ou <strong>descrição</strong>, leia o texto antes de usar e
          baixe uma ou várias num arquivo pronto para importar no RM.
        </>
      }
    >
      <div className="space-y-6">
        <Secao
          numero={1}
          titulo="Enviar fórmulas"
          descricao="No RM, exporte as fórmulas pelo cadastro de Fórmulas (gera um arquivo .TotvsFormula, com uma ou várias). O módulo sai do sistema da fórmula (F Financeiro, I Patrimônio, D Fiscal, C Contábil, T Estoque/Compras/Faturamento) se você não escolher. A mesma fórmula enviada de novo não duplica."
        >
          <label className="mb-3 block max-w-sm space-y-1">
            <span className={estilo.rotulo}>Módulo das fórmulas enviadas</span>
            <select value={moduloEnvio} onChange={(e) => setModuloEnvio(e.target.value)} className={estilo.campo} disabled={!!enviando}>
              <option value="">Pelo sistema de cada fórmula</option>
              {MODULOS.map((m) => (
                <option key={m.chave} value={m.chave}>
                  {m.nome}
                </option>
              ))}
            </select>
          </label>
          <AreaArquivos
            extensoes={[EXTENSAO]}
            titulo={fila.length ? `${fila.length} arquivo(s) escolhido(s) -- clique para trocar` : "Arraste os arquivos .TotvsFormula aqui ou clique para escolher"}
            dica="Um ou vários arquivos; até 4 MB cada"
            desabilitado={!!enviando}
            onArquivos={(aceitos, fora) => {
              setFila(aceitos);
              setRecusados(fora);
              setResultados([]);
            }}
          />
          {recusados.length > 0 && (
            <Aviso tipo="atencao" className="mt-3">
              Ignorei {recusados.length === 1 ? "um arquivo" : `${recusados.length} arquivos`} que não são {EXTENSAO}:{" "}
              {recusados.join(", ")}.
            </Aviso>
          )}
          {fila.length > 0 && !enviando && (
            <div className="mt-3 flex flex-wrap items-center gap-3">
              <ul className="flex min-w-0 flex-1 flex-wrap gap-1.5 text-xs">
                {fila.map((f) => (
                  <li key={f.name + f.size} className="rounded-full border border-line px-2 py-0.5 font-mono text-muted">
                    {f.name}
                  </li>
                ))}
              </ul>
              <button onClick={enviarTodos} className={estilo.botao}>
                Enviar {fila.length === 1 ? "arquivo" : `${fila.length} arquivos`}
              </button>
            </div>
          )}
          {enviando && (
            <div className="mt-4">
              <BarraProgresso feitos={enviando.feitos} total={enviando.total} rotulo="Lendo e guardando as fórmulas..." />
            </div>
          )}
          {resultados.length > 0 && !enviando && (
            <div className="mt-4 space-y-2">
              <Aviso tipo={resumoEnvio.erros ? "atencao" : "sucesso"}>
                <strong>{resumoEnvio.novas}</strong> fórmula(s) nova(s) na biblioteca
                {resumoEnvio.repetidas > 0 && <>, {resumoEnvio.repetidas} já estavam lá</>}
                {resumoEnvio.erros > 0 && <>, {resumoEnvio.erros} arquivo(s) com erro</>}.
              </Aviso>
              <ul className="divide-y divide-line rounded-lg border border-line text-xs">
                {resultados.map((r) => (
                  <li key={r.arquivo} className="flex flex-wrap items-center gap-2 px-3 py-2">
                    <span className="font-mono text-ink">{r.arquivo}</span>
                    {r.erro ? (
                      <span className="text-red-700 dark:text-red-300">{r.erro}</span>
                    ) : (
                      <span className="text-muted">
                        {r.adicionadas?.length ?? 0} nova(s)
                        {r.repetidas?.length ? `, ${r.repetidas.length} repetida(s)` : ""}
                        {r.adicionadas && r.adicionadas.length > 0 && r.adicionadas.length <= 6 && (
                          <> · {r.adicionadas.map((a) => a.codigo).join(", ")}</>
                        )}
                      </span>
                    )}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </Secao>

        <Secao
          numero={2}
          titulo="Encontrar e baixar"
          descricao="Pesquise pelo código, título ou descrição (sem acento, em qualquer ordem). Marque uma ou várias e baixe um .TotvsFormula só -- no RM, importe pelo processo de importação do cadastro de Fórmulas."
          direita={<Selo tipo="neutro">{totalGeral} na biblioteca</Selo>}
        >
          <FiltroModulos valor={modulo} contagens={contModulos} onChange={escolherModulo} />
          <div className="mt-3 flex flex-wrap items-center gap-3">
            <input
              value={busca}
              onChange={(e) => setBusca(e.target.value)}
              placeholder="Pesquisar: código (ex.: BC.009) ou título (ex.: base ipi)..."
              className={`${estilo.campo} min-w-[16rem] flex-1`}
              aria-label="Pesquisar fórmulas"
            />
            <label className="flex items-center gap-2 text-xs text-muted">
              <input type="checkbox" checked={noTexto} onChange={(e) => setNoTexto(e.target.checked)} />
              procurar também no texto da fórmula
            </label>
          </div>

          {sistemas.length > 0 && (
            <div className="mt-3 flex flex-wrap gap-2" role="group" aria-label="Filtrar por sistema">
              {[{ aplicacao: "", sistema: "Todos os sistemas", total: sistemas.reduce((n, s) => n + s.total, 0) }, ...sistemas].map((s) => (
                <button
                  key={s.aplicacao || "todos"}
                  onClick={() => setAplicacao(s.aplicacao)}
                  className={`rounded-full border px-3 py-1 text-xs transition ${
                    aplicacao === s.aplicacao
                      ? "border-brand bg-brand text-white"
                      : "border-line bg-paper text-ink hover:border-brand"
                  }`}
                >
                  {s.aplicacao && <span className="mr-1 font-mono font-bold">{s.aplicacao}</span>}
                  {s.sistema} <span className="opacity-70">({s.total})</span>
                </button>
              ))}
            </div>
          )}

          {erro && (
            <Aviso tipo="erro" className="mt-3">
              {erro}
            </Aviso>
          )}

          <div className="mt-4 flex flex-wrap items-center gap-2 rounded-lg border border-line bg-paper px-3 py-2 text-xs">
            <label className="flex items-center gap-2 text-ink">
              <input
                type="checkbox"
                checked={todasVisiveisMarcadas}
                disabled={!formulas.length}
                onChange={() =>
                  setSelecionadas((s) => {
                    const n = new Set(s);
                    formulas.forEach((f) => (todasVisiveisMarcadas ? n.delete(f.id) : n.add(f.id)));
                    return n;
                  })
                }
              />
              Marcar as exibidas
            </label>
            <span className="text-muted">
              {selecionadas.size} marcada(s) · {total} encontrada(s)
              {total > formulas.length && ` (mostrando ${formulas.length}: refine a pesquisa)`}
            </span>
            <span className="ml-auto flex gap-2">
              {selecionadas.size > 0 && (
                <button onClick={() => setSelecionadas(new Set())} className={estilo.botaoSecundario}>
                  Limpar seleção
                </button>
              )}
              <button
                onClick={() => baixar(Array.from(selecionadas), "selecao")}
                disabled={!selecionadas.size || baixando !== null}
                className={estilo.botao}
              >
                {baixando === "selecao" ? "Montando arquivo..." : `Baixar marcadas (${selecionadas.size})`}
              </button>
            </span>
          </div>

          <div className="mt-3 divide-y divide-line rounded-lg border border-line">
            {carregando && formulas.length === 0 && <p className="px-4 py-8 text-center text-sm text-muted">Carregando...</p>}
            {!carregando && formulas.length === 0 && (
              <p className="px-4 py-8 text-center text-sm text-muted">
                {totalGeral === 0
                  ? "A biblioteca ainda está vazia: envie o primeiro arquivo .TotvsFormula acima."
                  : `Nenhuma fórmula encontrada${busca ? ` para "${busca}"` : ""}.`}
              </p>
            )}
            {formulas.map((f) => (
              <div key={f.id} className={`px-3 py-2.5 ${selecionadas.has(f.id) ? "bg-brand/5" : ""}`}>
                <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
                  <input
                    type="checkbox"
                    checked={selecionadas.has(f.id)}
                    onChange={() => alternarSelecao(f.id)}
                    aria-label={`Marcar ${f.codigo}`}
                  />
                  <span className="min-w-[5.5rem] font-mono text-sm font-bold text-ink">{f.codigo}</span>
                  <span className="min-w-0 flex-1">
                    <span className="block text-sm text-ink">{f.titulo || <em className="text-muted">sem título</em>}</span>
                    {f.descricao && <span className="block text-xs text-muted">{f.descricao}</span>}
                  </span>
                  <span className="flex flex-wrap items-center gap-1.5">
                    <span title={f.sistema} className="rounded-full bg-brand/15 px-2 py-0.5 font-mono text-[11px] font-bold text-brand-light">
                      {f.aplicacao || "?"}
                    </span>
                    {f.codcoligada !== null && <Selo tipo="neutro">colig. {f.codcoligada}</Selo>}
                    {f.dependencias.length > 0 && <Selo tipo="neutro">usa {f.dependencias.length}</Selo>}
                    {f.versoes > 1 && <Selo tipo="atencao">{f.versoes} versões</Selo>}
                    {!modulo && f.modulos.length > 0 && <Selo tipo="neutro">{f.modulos.map(nomeDoModulo).join(" · ")}</Selo>}
                  </span>
                  <span className="flex gap-1.5">
                    <button onClick={() => alternarDetalhe(f)} aria-expanded={aberta === f.id} className={estilo.botaoSecundario}>
                      {aberta === f.id ? "Ocultar" : "Ver fórmula"}
                    </button>
                    <button
                      onClick={() => baixar([f.id], `f${f.id}`)}
                      disabled={baixando !== null}
                      className={estilo.botaoSecundario}
                    >
                      {baixando === `f${f.id}` ? "..." : "Baixar"}
                    </button>
                    <button onClick={() => abrirEdicao(f)} aria-expanded={editando === f.id} className={estilo.botaoSecundario}>
                      {editando === f.id ? "Fechar" : "Descrever"}
                    </button>
                    <button
                      onClick={() => excluir(f)}
                      disabled={excluindo === f.id}
                      className={`${estilo.botaoSecundario} hover:border-red-400 hover:text-red-600`}
                      aria-label={`Excluir ${f.codigo}`}
                    >
                      {excluindo === f.id ? "..." : "Excluir"}
                    </button>
                  </span>
                </div>
                {editando === f.id && edicao && (
                  <div className="mt-2 space-y-2 rounded-lg border border-line bg-paper p-3">
                    <label className="block space-y-1">
                      <span className={estilo.rotulo}>Descrição (o que a fórmula calcula e onde é usada)</span>
                      <textarea
                        value={edicao.descricao}
                        onChange={(e) => setEdicao({ ...edicao, descricao: e.target.value })}
                        rows={2}
                        maxLength={2000}
                        className={estilo.campo}
                      />
                    </label>
                    <fieldset>
                      <legend className={estilo.rotulo}>Módulos (nenhum marcado = pelo sistema da fórmula)</legend>
                      <div className="mt-1 flex flex-wrap gap-3 text-xs text-ink">
                        {MODULOS.map((m) => (
                          <label key={m.chave} className="flex items-center gap-1.5">
                            <input
                              type="checkbox"
                              checked={edicao.modulos.includes(m.chave)}
                              onChange={() =>
                                setEdicao({
                                  ...edicao,
                                  modulos: edicao.modulos.includes(m.chave)
                                    ? edicao.modulos.filter((x) => x !== m.chave)
                                    : [...edicao.modulos, m.chave],
                                })
                              }
                            />
                            {m.nome}
                          </label>
                        ))}
                      </div>
                    </fieldset>
                    <div className="flex gap-2">
                      <button onClick={() => salvarEdicao(f)} disabled={salvando} className={estilo.botao}>
                        {salvando ? "Salvando..." : "Salvar"}
                      </button>
                      <button onClick={() => setEditando(null)} className={estilo.botaoSecundario}>
                        Cancelar
                      </button>
                    </div>
                  </div>
                )}
                {aberta === f.id && (
                  <div className="mt-2 space-y-2 rounded-lg border border-line bg-paper p-3 text-xs">
                    <p className="text-muted">
                      <strong className="text-ink">{f.sistema}</strong> · enviada em {dataCurta(f.criado_em)} · arquivo{" "}
                      <span className="font-mono">{f.arquivo_origem}</span>
                    </p>
                    {detalhes[f.id] === undefined ? (
                      <p className="text-muted">Carregando o texto...</p>
                    ) : detalhes[f.id] === null ? (
                      <p className="text-red-700 dark:text-red-300">Não foi possível carregar o texto desta fórmula.</p>
                    ) : (
                      <>
                        <pre className="max-h-72 overflow-auto whitespace-pre-wrap break-words rounded-md border border-line bg-surface p-3 font-mono text-[12px] leading-relaxed text-ink">
                          {detalhes[f.id]!.texto || "(fórmula sem texto)"}
                        </pre>
                        {detalhes[f.id]!.dependencias.length > 0 && (
                          <p className="text-muted">
                            Usa as fórmulas{" "}
                            <span className="font-mono text-ink">{detalhes[f.id]!.dependencias.join(", ")}</span> -- elas vão
                            junto no arquivo baixado.
                          </p>
                        )}
                      </>
                    )}
                  </div>
                )}
              </div>
            ))}
          </div>
        </Secao>
      </div>
    </PaginaFerramenta>
  );
}
