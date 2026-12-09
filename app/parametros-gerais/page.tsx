"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { FiltroModulos } from "../components/modulos";
import { AreaArquivos, Aviso, BarraProgresso, PaginaFerramenta, Secao, Selo, erroDaApi, estilo } from "../components/ui";
import { baixarBlob } from "../lib/download";
import { MODULOS, POR_CHAVE, ehModulo, gravarModuloNaUrl, moduloDaUrl, nomeBibliotecaParametros, nomeDoModulo } from "../lib/modulos";

type Arquivo = {
  chave?: string; // base fixa
  id?: number; // enviado
  nome: string;
  modulos: string[];
  categoria: string;
  descricao: string;
  codigo: string;
  sistema: string;
  total: number;
  nome_original: string | null;
  mesmo_conteudo: number;
  personalizado: boolean;
  criado_em?: string | null;
};
type Parametro = { parametro: string; classe: string; tipo: string; valor: string | null };
type Resumo = {
  codigo: string;
  sistema: string;
  total: number;
  paginas: { pagina: string; parametros: Parametro[] }[];
  relacionadas: string[];
};
type ResultadoEnvio = { nome: string; nomeAmigavel?: string; total?: number; repetido?: boolean; erro?: string };
type Edicao = { nome: string; descricao: string; categoria: string; modulos: string[] };

const chave = (a: Arquivo) => (a.personalizado ? `p-${a.id}` : `b-${a.chave}`);
const alvo = (a: Arquivo): Record<string, string> => (a.personalizado ? { id: String(a.id) } : { chave: a.chave ?? "" });

function nomeDoDownload(r: Response, padrao: string) {
  const m = /filename\*=UTF-8''([^;]+)/.exec(r.headers.get("content-disposition") ?? "");
  return m ? decodeURIComponent(m[1]) : padrao;
}

const semAcento = (t: string | null) =>
  (t ?? "")
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .toLowerCase();

export default function ParametrosGeraisPage() {
  // Filtros
  const [modulo, setModulo] = useState<string>("");
  const [categoria, setCategoria] = useState("");
  const [busca, setBusca] = useState("");
  const [pronto, setPronto] = useState(false); // já leu ?modulo= da URL

  // Envio
  const [fila, setFila] = useState<File[]>([]);
  const [recusados, setRecusados] = useState<string[]>([]);
  const [enviando, setEnviando] = useState<{ feitos: number; total: number } | null>(null);
  const [resultados, setResultados] = useState<ResultadoEnvio[]>([]);
  const [moduloEnvio, setModuloEnvio] = useState("");
  const [categoriaEnvio, setCategoriaEnvio] = useState("");

  // Biblioteca
  const [arquivos, setArquivos] = useState<Arquivo[]>([]);
  const [contModulos, setContModulos] = useState<Record<string, number>>({});
  const [contCategorias, setContCategorias] = useState<Record<string, number>>({});
  const [carregando, setCarregando] = useState(true);
  const [erro, setErro] = useState<string | null>(null);
  // Marcados guardam o próprio arquivo: continuam valendo quando a pesquisa muda.
  const [selecionados, setSelecionados] = useState<Map<string, Arquivo>>(new Map());
  const [aberto, setAberto] = useState<string | null>(null);
  const [resumos, setResumos] = useState<Record<string, Resumo | null>>({});
  const [filtroParametro, setFiltroParametro] = useState("");
  const [baixando, setBaixando] = useState<string | null>(null);
  const [excluindo, setExcluindo] = useState<string | null>(null);
  const [editando, setEditando] = useState<string | null>(null);
  const [edicao, setEdicao] = useState<Edicao | null>(null);
  const [salvando, setSalvando] = useState(false);
  const idBusca = useRef(0);

  useEffect(() => {
    const m = moduloDaUrl();
    setModulo(m);
    setModuloEnvio(m);
    setBusca(new URLSearchParams(window.location.search).get("q") ?? ""); // vindo do interpretador da MIT
    setPronto(true);
  }, []);

  function escolherModulo(m: string) {
    setModulo(m);
    setCategoria("");
    if (!fila.length) setModuloEnvio(m);
    gravarModuloNaUrl(m);
  }

  const carregar = useCallback(async () => {
    const id = ++idBusca.current;
    setCarregando(true);
    try {
      const r = await fetch(`/api/parametros/listar?${new URLSearchParams({ q: busca, modulo, categoria })}`);
      if (!r.ok) throw new Error(await erroDaApi(r, "Não foi possível carregar os arquivos."));
      const dados = await r.json();
      if (id !== idBusca.current) return;
      setArquivos(dados.arquivos ?? []);
      setContModulos(dados.modulos ?? {});
      setContCategorias(dados.categorias ?? {});
      setErro(null);
    } catch (e) {
      if (id === idBusca.current) setErro(e instanceof Error ? e.message : "Não foi possível carregar os arquivos.");
    } finally {
      if (id === idBusca.current) setCarregando(false);
    }
  }, [busca, modulo, categoria]);

  useEffect(() => {
    if (!pronto) return;
    const t = setTimeout(carregar, 250);
    return () => clearTimeout(t);
  }, [carregar, pronto]);

  async function enviarTodos() {
    if (!fila.length) return;
    const lista = fila;
    setEnviando({ feitos: 0, total: lista.length });
    setResultados([]);
    const saida: ResultadoEnvio[] = [];
    for (const [i, arq] of lista.entries()) {
      try {
        const corpo = new FormData();
        corpo.append("arquivo", arq);
        const params = new URLSearchParams({ modulo: moduloEnvio, categoria: categoriaEnvio.trim() });
        const r = await fetch(`/api/parametros/enviar?${params}`, { method: "POST", body: corpo });
        if (!r.ok) throw new Error(await erroDaApi(r, "Não foi possível enviar."));
        const d = await r.json();
        saida.push({ nome: arq.name, nomeAmigavel: d.nome, total: d.total, repetido: d.repetido });
      } catch (e) {
        saida.push({ nome: arq.name, erro: e instanceof Error ? e.message : "Não foi possível enviar." });
      }
      setResultados([...saida]);
      setEnviando({ feitos: i + 1, total: lista.length });
    }
    setEnviando(null);
    setFila([]);
    await carregar();
  }

  async function baixarUm(a: Arquivo) {
    setBaixando(chave(a));
    setErro(null);
    try {
      const r = await fetch(`/api/parametros/baixar?${new URLSearchParams(alvo(a))}`);
      if (!r.ok) throw new Error(await erroDaApi(r, `Não foi possível baixar "${a.nome}".`));
      baixarBlob(await r.blob(), nomeDoDownload(r, `${a.nome}.xml`));
    } catch (e) {
      setErro(e instanceof Error ? e.message : "Não foi possível baixar.");
    } finally {
      setBaixando(null);
    }
  }

  async function baixarSelecionados() {
    const escolhidos = Array.from(selecionados.values());
    if (!escolhidos.length) return;
    if (escolhidos.length === 1) return baixarUm(escolhidos[0]);
    setBaixando("zip");
    setErro(null);
    try {
      const r = await fetch("/api/parametros/baixar-varios", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          chaves: escolhidos.filter((a) => !a.personalizado).map((a) => a.chave),
          ids: escolhidos.filter((a) => a.personalizado).map((a) => a.id),
        }),
      });
      if (!r.ok) throw new Error(await erroDaApi(r, "Não foi possível montar o .zip."));
      baixarBlob(await r.blob(), nomeDoDownload(r, "parametros_gerais.zip"));
    } catch (e) {
      setErro(e instanceof Error ? e.message : "Não foi possível baixar.");
    } finally {
      setBaixando(null);
    }
  }

  async function alternarResumo(a: Arquivo) {
    const k = chave(a);
    if (aberto === k) {
      setAberto(null);
      return;
    }
    setAberto(k);
    setFiltroParametro("");
    if (resumos[k] !== undefined) return;
    try {
      const r = await fetch(`/api/parametros/resumo?${new URLSearchParams(alvo(a))}`);
      if (!r.ok) throw new Error();
      const d = await r.json();
      setResumos((x) => ({ ...x, [k]: d }));
    } catch {
      setResumos((x) => ({ ...x, [k]: null }));
    }
  }

  function abrirEdicao(a: Arquivo) {
    const k = chave(a);
    if (editando === k) {
      setEditando(null);
      return;
    }
    setEditando(k);
    setEdicao({ nome: a.nome, descricao: a.descricao, categoria: a.categoria, modulos: a.modulos });
  }

  async function salvarEdicao(a: Arquivo) {
    if (!edicao) return;
    setSalvando(true);
    setErro(null);
    try {
      const r = await fetch("/api/parametros/cadastro", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ...(a.personalizado ? { id: a.id } : { chave: a.chave }), ...edicao }),
      });
      if (!r.ok) throw new Error(await erroDaApi(r, "Não foi possível salvar."));
      setEditando(null);
      setResumos((x) => {
        const n = { ...x };
        delete n[chave(a)]; // o nome mudou: as páginas relacionadas também
        return n;
      });
      await carregar();
    } catch (e) {
      setErro(e instanceof Error ? e.message : "Não foi possível salvar.");
    } finally {
      setSalvando(false);
    }
  }

  async function excluir(a: Arquivo) {
    if (!a.personalizado || a.id === undefined) return;
    if (!window.confirm(`Excluir "${a.nome}"?\n\nEle some da biblioteca de todo mundo (a exclusão fica registrada e pode ser desfeita por quem administra o banco).`))
      return;
    setExcluindo(chave(a));
    try {
      const r = await fetch(`/api/parametros/${a.id}`, { method: "DELETE" });
      if (!r.ok) throw new Error(await erroDaApi(r, "Não foi possível excluir."));
      setSelecionados((s) => {
        const n = new Map(s);
        n.delete(chave(a));
        return n;
      });
      await carregar();
    } catch (e) {
      setErro(e instanceof Error ? e.message : "Não foi possível excluir.");
    } finally {
      setExcluindo(null);
    }
  }

  const todosMarcados = arquivos.length > 0 && arquivos.every((a) => selecionados.has(chave(a)));
  const enviados = arquivos.filter((a) => a.personalizado).length;

  // Agrupa por módulo principal + categoria, na ordem que a API devolveu.
  const grupos = useMemo(() => {
    const mapa = new Map<string, { titulo: string; itens: Arquivo[] }>();
    for (const a of arquivos) {
      const mod = modulo || a.modulos[0] || "";
      const k = `${mod}|${a.categoria}`;
      const titulo = modulo ? a.categoria : `${a.modulos.map(nomeDoModulo).join(" · ")} › ${a.categoria}`;
      if (!mapa.has(k)) mapa.set(k, { titulo, itens: [] });
      mapa.get(k)!.itens.push(a);
    }
    return Array.from(mapa.values());
  }, [arquivos, modulo]);

  const resumoAberto = aberto ? resumos[aberto] : undefined;
  const paginasFiltradas = useMemo(() => {
    if (!resumoAberto) return [];
    const relacionadas = new Set(resumoAberto.relacionadas);
    // As páginas da tela do nome vêm primeiro.
    const ordenadas = [...resumoAberto.paginas].sort((x, y) => Number(relacionadas.has(y.pagina)) - Number(relacionadas.has(x.pagina)));
    const termo = semAcento(filtroParametro).trim();
    if (!termo) return ordenadas;
    const casa = (t: string | null) => semAcento(t).includes(termo);
    return ordenadas
      .map((p) => ({
        ...p,
        parametros: casa(p.pagina) ? p.parametros : p.parametros.filter((x) => casa(x.parametro) || casa(x.valor)),
      }))
      .filter((p) => p.parametros.length);
  }, [resumoAberto, filtroParametro]);

  const doModulo = ehModulo(modulo) ? POR_CHAVE[modulo] : null;

  return (
    <PaginaFerramenta
      titulo={doModulo ? `${nomeBibliotecaParametros(doModulo.chave)} — ${doModulo.nome}` : nomeBibliotecaParametros()}
      selo="biblioteca de parametrização"
      voltarPara={doModulo ? { href: `/modulos/${doModulo.chave}`, rotulo: doModulo.nome } : null}
      descricao={
        <>
          XMLs de parâmetros exportados pelo RM, organizados por módulo e categoria. Cada arquivo traz os parâmetros do
          sistema inteiro; o nome diz qual tela o analista configurou, e essa tela aparece em destaque ao ver os
          parâmetros. Suba os seus, descreva para que servem e baixe um ou vários de uma vez.
        </>
      }
    >
      <div className="space-y-6">
        <Secao
          numero={1}
          titulo="Encontrar e baixar"
          descricao="Filtre pelo módulo e pela categoria, ou pesquise pelo nome, descrição ou código (ex.: baixa, lote, 02.05)."
          direita={
            <Selo tipo="neutro">
              {arquivos.length - enviados} da base{enviados > 0 ? ` + ${enviados} enviado(s)` : ""}
            </Selo>
          }
        >
          <FiltroModulos valor={modulo} contagens={contModulos} onChange={escolherModulo} />

          {Object.keys(contCategorias).length > 1 && (
            <div className="mt-3 flex flex-wrap gap-1.5" role="group" aria-label="Filtrar por categoria">
              <button
                type="button"
                onClick={() => setCategoria("")}
                aria-pressed={!categoria}
                className={`rounded-full border px-2.5 py-0.5 text-[11px] transition ${!categoria ? "border-action bg-action/10 text-action" : "border-line text-muted hover:border-brand hover:text-ink"}`}
              >
                Todas as categorias
              </button>
              {Object.entries(contCategorias).map(([c, n]) => (
                <button
                  key={c}
                  type="button"
                  onClick={() => setCategoria(categoria === c ? "" : c)}
                  aria-pressed={categoria === c}
                  className={`rounded-full border px-2.5 py-0.5 text-[11px] transition ${categoria === c ? "border-action bg-action/10 text-action" : "border-line text-muted hover:border-brand hover:text-ink"}`}
                >
                  {c} <span className="opacity-70">{n}</span>
                </button>
              ))}
            </div>
          )}

          <input
            value={busca}
            onChange={(e) => setBusca(e.target.value)}
            placeholder="Pesquisar pelo nome, descrição, categoria ou código..."
            className={`${estilo.campo} mt-3`}
            aria-label="Pesquisar arquivos de parâmetros"
          />

          {erro && (
            <Aviso tipo="erro" className="mt-3">
              {erro}
            </Aviso>
          )}

          <div className="mt-4 flex flex-wrap items-center gap-2 rounded-lg border border-line bg-paper px-3 py-2 text-xs">
            <label className="flex items-center gap-2 text-ink">
              <input
                type="checkbox"
                checked={todosMarcados}
                disabled={!arquivos.length}
                onChange={() =>
                  setSelecionados((s) => {
                    const n = new Map(s);
                    arquivos.forEach((a) => (todosMarcados ? n.delete(chave(a)) : n.set(chave(a), a)));
                    return n;
                  })
                }
              />
              Marcar os exibidos
            </label>
            <span className="text-muted">{selecionados.size} marcado(s)</span>
            <span className="ml-auto flex gap-2">
              {selecionados.size > 0 && (
                <button onClick={() => setSelecionados(new Map())} className={estilo.botaoSecundario}>
                  Limpar seleção
                </button>
              )}
              <button onClick={baixarSelecionados} disabled={!selecionados.size || baixando !== null} className={estilo.botao}>
                {baixando === "zip"
                  ? "Montando .zip..."
                  : selecionados.size > 1
                    ? `Baixar marcados (.zip, ${selecionados.size})`
                    : "Baixar marcado"}
              </button>
            </span>
          </div>

          <div className="mt-3 space-y-4">
            {carregando && arquivos.length === 0 && <p className="px-4 py-8 text-center text-sm text-muted">Carregando...</p>}
            {!carregando && arquivos.length === 0 && (
              <p className="rounded-lg border border-line px-4 py-8 text-center text-sm text-muted">
                Nenhum arquivo encontrado{busca ? ` para "${busca}"` : ""}.
              </p>
            )}
            {grupos.map((g) => (
              <div key={g.titulo}>
                <p className="mb-1.5 text-xs font-semibold uppercase tracking-wide text-muted">
                  {g.titulo} <span className="font-normal normal-case">({g.itens.length})</span>
                </p>
                <div className="divide-y divide-line rounded-lg border border-line">
                  {g.itens.map((a) => {
                    const k = chave(a);
                    return (
                      <div key={k} className={`px-3 py-2.5 ${selecionados.has(k) ? "bg-brand/5" : ""}`}>
                        <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
                          <input
                            type="checkbox"
                            checked={selecionados.has(k)}
                            onChange={() =>
                              setSelecionados((s) => {
                                const n = new Map(s);
                                if (n.has(k)) n.delete(k);
                                else n.set(k, a);
                                return n;
                              })
                            }
                            aria-label={`Marcar ${a.nome}`}
                          />
                          <span className="min-w-0 flex-1">
                            <span className="block text-sm font-medium text-ink">{a.nome}</span>
                            {a.descricao && <span className="block text-xs text-muted">{a.descricao}</span>}
                          </span>
                          <span className="flex flex-wrap items-center gap-1.5">
                            <span title={a.sistema} className="rounded-full bg-brand/15 px-2 py-0.5 font-mono text-[11px] font-bold text-brand-light">
                              {a.codigo}
                            </span>
                            <Selo tipo="neutro">{a.total} parâmetros</Selo>
                            {a.personalizado && <Selo tipo="ok">enviado</Selo>}
                          </span>
                          <span className="flex gap-1.5">
                            <button onClick={() => alternarResumo(a)} aria-expanded={aberto === k} className={estilo.botaoSecundario}>
                              {aberto === k ? "Ocultar" : "Ver parâmetros"}
                            </button>
                            <button onClick={() => baixarUm(a)} disabled={baixando !== null} className={estilo.botaoSecundario}>
                              {baixando === k ? "..." : "Baixar"}
                            </button>
                            <button onClick={() => abrirEdicao(a)} aria-expanded={editando === k} className={estilo.botaoSecundario}>
                              {editando === k ? "Fechar" : "Descrever"}
                            </button>
                            {a.personalizado && (
                              <button
                                onClick={() => excluir(a)}
                                disabled={excluindo === k}
                                className={`${estilo.botaoSecundario} hover:border-red-400 hover:text-red-600`}
                              >
                                {excluindo === k ? "..." : "Excluir"}
                              </button>
                            )}
                          </span>
                        </div>

                        {editando === k && edicao && (
                          <div className="mt-2 grid gap-2 rounded-lg border border-line bg-paper p-3 sm:grid-cols-2">
                            <label className="space-y-1">
                              <span className={estilo.rotulo}>Nome</span>
                              <input value={edicao.nome} onChange={(e) => setEdicao({ ...edicao, nome: e.target.value })} className={estilo.campo} />
                            </label>
                            <label className="space-y-1">
                              <span className={estilo.rotulo}>Categoria</span>
                              <input
                                value={edicao.categoria}
                                onChange={(e) => setEdicao({ ...edicao, categoria: e.target.value })}
                                className={estilo.campo}
                                list="categorias-parametros"
                              />
                            </label>
                            <label className="space-y-1 sm:col-span-2">
                              <span className={estilo.rotulo}>Finalidade (o que este arquivo configura e quando usar)</span>
                              <textarea
                                value={edicao.descricao}
                                onChange={(e) => setEdicao({ ...edicao, descricao: e.target.value })}
                                rows={2}
                                maxLength={2000}
                                className={estilo.campo}
                              />
                            </label>
                            <fieldset className="sm:col-span-2">
                              <legend className={estilo.rotulo}>Módulos</legend>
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
                            <p className="text-[11px] text-muted sm:col-span-2">
                              Campo vazio volta ao padrão do arquivo{a.nome_original ? ` (nome original: ${a.nome_original})` : ""}. Vale
                              para todo mundo.
                            </p>
                            <div className="flex gap-2 sm:col-span-2">
                              <button onClick={() => salvarEdicao(a)} disabled={salvando} className={estilo.botao}>
                                {salvando ? "Salvando..." : "Salvar"}
                              </button>
                              <button onClick={() => setEditando(null)} className={estilo.botaoSecundario}>
                                Cancelar
                              </button>
                            </div>
                          </div>
                        )}

                        {aberto === k && (
                          <div className="mt-2 rounded-lg border border-line bg-paper p-3 text-xs">
                            {resumoAberto === undefined ? (
                              <p className="text-muted">Lendo o arquivo...</p>
                            ) : resumoAberto === null ? (
                              <p className="text-red-700 dark:text-red-300">Não foi possível ler os parâmetros deste arquivo.</p>
                            ) : (
                              <>
                                <div className="flex flex-wrap items-center gap-3">
                                  <p className="text-muted">
                                    <strong className="text-ink">{resumoAberto.sistema}</strong> · {resumoAberto.total} parâmetros em{" "}
                                    {resumoAberto.paginas.length} páginas
                                    {resumoAberto.relacionadas.length > 0 && (
                                      <>
                                        {" "}
                                        · tela deste arquivo: <strong className="text-ink">{resumoAberto.relacionadas.join(", ")}</strong>
                                      </>
                                    )}
                                  </p>
                                  <input
                                    value={filtroParametro}
                                    onChange={(e) => setFiltroParametro(e.target.value)}
                                    placeholder="Filtrar página, parâmetro ou valor..."
                                    className={`${estilo.campo} ml-auto w-64 py-1 text-xs`}
                                  />
                                </div>
                                {a.mesmo_conteudo > 0 && (
                                  <p className="mt-2 text-muted">
                                    O mesmo arquivo aparece com outros {a.mesmo_conteudo} nome(s) na biblioteca (cada um mostra outra tela
                                    do mesmo sistema).
                                  </p>
                                )}
                                <div className="mt-3 max-h-[28rem] space-y-3 overflow-auto pr-1">
                                  {paginasFiltradas.length === 0 && <p className="text-muted">Nada encontrado com esse filtro.</p>}
                                  {paginasFiltradas.map((p) => {
                                    const destaque = resumoAberto.relacionadas.includes(p.pagina);
                                    return (
                                      <div key={p.pagina} className={destaque ? "rounded-md border border-brand/40 bg-brand/5 p-2" : ""}>
                                        <p className="font-semibold text-ink">
                                          {p.pagina} <span className="font-normal text-muted">({p.parametros.length})</span>
                                          {destaque && <span className="ml-2 text-[10px] font-medium uppercase text-brand-light">tela do nome</span>}
                                        </p>
                                        <table className="mt-1 w-full table-fixed border-collapse">
                                          <tbody>
                                            {p.parametros.map((x, i) => (
                                              <tr key={`${x.parametro}-${i}`} className="border-t border-line/60">
                                                <td className="w-1/2 truncate py-1 pr-2 font-mono text-ink" title={x.classe}>
                                                  {x.parametro}
                                                </td>
                                                <td className="w-20 py-1 pr-2 text-muted">{x.tipo}</td>
                                                <td className="truncate py-1 font-mono text-ink" title={x.valor ?? ""}>
                                                  {x.valor ?? <span className="text-muted">(vazio)</span>}
                                                </td>
                                              </tr>
                                            ))}
                                          </tbody>
                                        </table>
                                      </div>
                                    );
                                  })}
                                </div>
                              </>
                            )}
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              </div>
            ))}
          </div>
          <datalist id="categorias-parametros">
            {Object.keys(contCategorias).map((c) => (
              <option key={c} value={c} />
            ))}
          </datalist>
        </Secao>

        <Secao
          numero={2}
          titulo="Enviar arquivos de parâmetros"
          descricao="XMLs exportados pelos parâmetros do RM. O módulo sai do código do arquivo (01 Contábil, 02 Financeiro, 03 Fiscal, 04 Compras, Estoque e Faturamento, 05 Patrimônio) se você não escolher; o nome vira um nome legível. O mesmo arquivo não duplica."
        >
          <div className="mb-3 grid gap-3 sm:grid-cols-2">
            <label className="space-y-1">
              <span className={estilo.rotulo}>Módulo</span>
              <select value={moduloEnvio} onChange={(e) => setModuloEnvio(e.target.value)} className={estilo.campo} disabled={!!enviando}>
                <option value="">Pelo código do arquivo</option>
                {MODULOS.map((m) => (
                  <option key={m.chave} value={m.chave}>
                    {m.nome}
                  </option>
                ))}
              </select>
            </label>
            <label className="space-y-1">
              <span className={estilo.rotulo}>Categoria (opcional)</span>
              <input
                value={categoriaEnvio}
                onChange={(e) => setCategoriaEnvio(e.target.value)}
                placeholder="Ex.: Contas a pagar"
                list="categorias-parametros"
                className={estilo.campo}
                disabled={!!enviando}
              />
            </label>
          </div>
          <AreaArquivos
            extensoes={[".xml"]}
            titulo={fila.length ? `${fila.length} arquivo(s) escolhido(s) -- clique para trocar` : "Arraste os XMLs de parâmetros aqui ou clique para escolher"}
            dica="Um ou vários arquivos .xml; até 5 MB cada"
            desabilitado={!!enviando}
            onArquivos={(aceitos, fora) => {
              setFila(aceitos);
              setRecusados(fora);
              setResultados([]);
            }}
          />
          {recusados.length > 0 && (
            <Aviso tipo="atencao" className="mt-3">
              Ignorei o(s) arquivo(s) que não são .xml: {recusados.join(", ")}.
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
              <BarraProgresso feitos={enviando.feitos} total={enviando.total} rotulo="Validando e guardando..." />
            </div>
          )}
          {resultados.length > 0 && !enviando && (
            <ul className="mt-4 divide-y divide-line rounded-lg border border-line text-xs">
              {resultados.map((r) => (
                <li key={r.nome} className="flex flex-wrap items-center gap-2 px-3 py-2">
                  <span className="font-mono text-ink">{r.nome}</span>
                  {r.erro ? (
                    <span className="text-red-700 dark:text-red-300">{r.erro}</span>
                  ) : r.repetido ? (
                    <Selo tipo="neutro">já estava na biblioteca</Selo>
                  ) : (
                    <Selo tipo="ok">
                      guardado como “{r.nomeAmigavel}” · {r.total} parâmetros
                    </Selo>
                  )}
                </li>
              ))}
            </ul>
          )}
        </Secao>
      </div>
    </PaginaFerramenta>
  );
}
