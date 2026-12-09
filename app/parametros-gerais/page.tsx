"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { AreaArquivos, Aviso, BarraProgresso, PaginaFerramenta, Secao, Selo, erroDaApi, estilo } from "../components/ui";
import { baixarBlob } from "../lib/download";

type Arquivo = {
  nome: string;
  codigo: string;
  sistema: string;
  total: number;
  personalizado: boolean;
  id?: number;
  criado_em?: string | null;
};
type Parametro = { parametro: string; classe: string; tipo: string; valor: string | null };
type Resumo = { codigo: string; sistema: string; total: number; paginas: { pagina: string; parametros: Parametro[] }[] };
type ResultadoEnvio = { nome: string; total?: number; repetido?: boolean; erro?: string };

const chave = (a: Arquivo) => (a.personalizado ? `p-${a.id}` : `b-${a.nome}`);

function nomeDoDownload(r: Response, padrao: string) {
  const m = /filename\*=UTF-8''([^;]+)/.exec(r.headers.get("content-disposition") ?? "");
  return m ? decodeURIComponent(m[1]) : padrao;
}

export default function ParametrosGeraisPage() {
  // Envio
  const [fila, setFila] = useState<File[]>([]);
  const [recusados, setRecusados] = useState<string[]>([]);
  const [enviando, setEnviando] = useState<{ feitos: number; total: number } | null>(null);
  const [resultados, setResultados] = useState<ResultadoEnvio[]>([]);

  // Biblioteca
  const [busca, setBusca] = useState("");
  const [arquivos, setArquivos] = useState<Arquivo[]>([]);
  const [carregando, setCarregando] = useState(true);
  const [erro, setErro] = useState<string | null>(null);
  // Marcados guardam o próprio arquivo: continuam valendo quando a pesquisa muda.
  const [selecionados, setSelecionados] = useState<Map<string, Arquivo>>(new Map());
  const [aberto, setAberto] = useState<string | null>(null);
  const [resumos, setResumos] = useState<Record<string, Resumo | null>>({});
  const [filtroParametro, setFiltroParametro] = useState("");
  const [baixando, setBaixando] = useState<string | null>(null);
  const [excluindo, setExcluindo] = useState<string | null>(null);
  const idBusca = useRef(0);

  const carregar = useCallback(async () => {
    const id = ++idBusca.current;
    setCarregando(true);
    try {
      const r = await fetch(`/api/parametros/listar?${new URLSearchParams({ q: busca })}`);
      if (!r.ok) throw new Error(await erroDaApi(r, "Não foi possível carregar os arquivos."));
      const dados = await r.json();
      if (id !== idBusca.current) return;
      setArquivos(dados.arquivos ?? []);
      setErro(null);
    } catch (e) {
      if (id === idBusca.current) setErro(e instanceof Error ? e.message : "Não foi possível carregar os arquivos.");
    } finally {
      if (id === idBusca.current) setCarregando(false);
    }
  }, [busca]);

  useEffect(() => {
    const t = setTimeout(carregar, 250);
    return () => clearTimeout(t);
  }, [carregar]);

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
        const r = await fetch("/api/parametros/enviar", { method: "POST", body: corpo });
        if (!r.ok) throw new Error(await erroDaApi(r, "Não foi possível enviar."));
        const d = await r.json();
        saida.push({ nome: arq.name, total: d.total, repetido: d.repetido });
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
      const params: Record<string, string> = a.personalizado ? { id: String(a.id) } : { arquivo: a.nome };
      const r = await fetch(`/api/parametros/baixar?${new URLSearchParams(params)}`);
      if (!r.ok) throw new Error(await erroDaApi(r, `Não foi possível baixar "${a.nome}".`));
      baixarBlob(await r.blob(), nomeDoDownload(r, a.nome));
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
          arquivos: escolhidos.filter((a) => !a.personalizado).map((a) => a.nome),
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
      const params: Record<string, string> = a.personalizado ? { id: String(a.id) } : { arquivo: a.nome };
      const r = await fetch(`/api/parametros/resumo?${new URLSearchParams(params)}`);
      if (!r.ok) throw new Error();
      const d = await r.json();
      setResumos((x) => ({ ...x, [k]: d }));
    } catch {
      setResumos((x) => ({ ...x, [k]: null }));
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

  const resumoAberto = aberto ? resumos[aberto] : undefined;
  const paginasFiltradas = useMemo(() => {
    if (!resumoAberto) return [];
    const termo = filtroParametro
      .normalize("NFD")
      .replace(/[̀-ͯ]/g, "")
      .toLowerCase()
      .trim();
    if (!termo) return resumoAberto.paginas;
    const casa = (t: string | null) =>
      (t ?? "")
        .normalize("NFD")
        .replace(/[̀-ͯ]/g, "")
        .toLowerCase()
        .includes(termo);
    return resumoAberto.paginas
      .map((p) => ({
        ...p,
        parametros: casa(p.pagina) ? p.parametros : p.parametros.filter((x) => casa(x.parametro) || casa(x.valor)),
      }))
      .filter((p) => p.parametros.length);
  }, [resumoAberto, filtroParametro]);

  return (
    <PaginaFerramenta
      titulo="Parâmetros Gerais"
      selo="biblioteca de parametrização"
      descricao={
        <>
          Arquivos de parâmetros gerais exportados pelo RM, prontos para reaproveitar: veja o que cada um configura (página
          por página, com os valores), suba os seus e baixe um ou vários de uma vez.
        </>
      }
    >
      <div className="space-y-6">
        <Secao
          numero={1}
          titulo="Enviar arquivos de parâmetros"
          descricao="XMLs exportados pelos parâmetros do RM (ex.: Gestão de Estoque, Compras e Faturamento). Ficam na biblioteca para todo mundo; o mesmo arquivo não duplica."
        >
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
                    <Selo tipo="ok">guardado · {r.total} parâmetros</Selo>
                  )}
                </li>
              ))}
            </ul>
          )}
        </Secao>

        <Secao
          numero={2}
          titulo="Encontrar e baixar"
          descricao="Pesquise pelo nome do arquivo (ex.: preços, numeração, lote). Ver parâmetros mostra cada página do assistente do RM com os valores."
          direita={
            <Selo tipo="neutro">
              {arquivos.length - enviados} da base{enviados > 0 ? ` + ${enviados} enviado(s)` : ""}
            </Selo>
          }
        >
          <input
            value={busca}
            onChange={(e) => setBusca(e.target.value)}
            placeholder="Pesquisar pelo nome do arquivo..."
            className={estilo.campo}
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

          <div className="mt-3 divide-y divide-line rounded-lg border border-line">
            {carregando && arquivos.length === 0 && <p className="px-4 py-8 text-center text-sm text-muted">Carregando...</p>}
            {!carregando && arquivos.length === 0 && (
              <p className="px-4 py-8 text-center text-sm text-muted">Nenhum arquivo encontrado{busca ? ` para "${busca}"` : ""}.</p>
            )}
            {arquivos.map((a) => {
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
                    <span className="min-w-0 flex-1 font-mono text-sm text-ink">{a.nome}</span>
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
                            </p>
                            <input
                              value={filtroParametro}
                              onChange={(e) => setFiltroParametro(e.target.value)}
                              placeholder="Filtrar página, parâmetro ou valor..."
                              className={`${estilo.campo} ml-auto w-64 py-1 text-xs`}
                            />
                          </div>
                          <div className="mt-3 max-h-[28rem] space-y-3 overflow-auto pr-1">
                            {paginasFiltradas.length === 0 && <p className="text-muted">Nada encontrado com esse filtro.</p>}
                            {paginasFiltradas.map((p) => (
                              <div key={p.pagina}>
                                <p className="font-semibold text-ink">
                                  {p.pagina} <span className="font-normal text-muted">({p.parametros.length})</span>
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
                            ))}
                          </div>
                        </>
                      )}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </Secao>
      </div>
    </PaginaFerramenta>
  );
}
