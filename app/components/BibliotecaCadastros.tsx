"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { baixarBlob } from "../lib/download";
import { POR_CHAVE, type ChaveModulo } from "../lib/modulos";
import { emPartes, lerArquivoJson, lerRegistros, textoEnvelope, type Registro } from "../lib/registros";
import { PostmanRm } from "./PostmanRm";
import { AreaArquivos, Aviso, BarraProgresso, PaginaFerramenta, Secao, Selo, erroDaApi, estilo } from "./ui";

/**
 * Biblioteca de cadastros em JSON (séries, tipos de documento, tributos, locais de estoque,
 * grupos de patrimônio): o analista sobe o JSON do GET do RM (vários arquivos de uma vez, ou
 * guarda direto a resposta de um GET feito na seção 3), classifica, encontra e leva vários
 * registros para o envio em massa (POST, um por chamada, pelo Postman facilitado). A
 * configuração de cada tipo vem de /api/cadastros/tipos.
 */

export type TipoCadastro = {
  chave: string;
  titulo: string;
  singular: string;
  modulo: ChaveModulo;
  tabela: string;
  dataserver: string;
  campo_chave: string;
  sugestoes: string[];
  dataserver_confirmado?: boolean;
  descricao?: string;
  coligada?: string;
};

type Item = {
  id: number;
  codigo: string;
  nome: string;
  codcoligada: number | null;
  classificacoes: string[];
  descricao: string;
  arquivo_origem: string;
  criado_em: string | null;
};
type Classificacao = { nome: string; total: number };
type ContagemColigada = { coligada: number | null; total: number };
type ResultadoEnvio = {
  arquivo: string;
  adicionados?: { codigo: string }[];
  repetidos?: unknown[];
  recusados?: unknown[];
  campos_limpos?: number;
  erro?: string;
};

/** Junta o resultado das partes de um mesmo arquivo. */
function somar(arquivo: string, partes: ResultadoEnvio[]): ResultadoEnvio {
  return {
    arquivo,
    adicionados: partes.flatMap((p) => p.adicionados ?? []),
    repetidos: partes.flatMap((p) => p.repetidos ?? []),
    recusados: partes.flatMap((p) => p.recusados ?? []),
    campos_limpos: partes.reduce((n, p) => n + (p.campos_limpos ?? 0), 0),
  };
}

const SEM = "__sem__";

const chaveArquivo = (f: File) => `${f.name}|${f.size}|${f.lastModified}`;

function dataCurta(iso: string | null) {
  if (!iso) return "";
  const d = new Date(iso.endsWith("Z") ? iso : `${iso}Z`);
  return Number.isNaN(d.getTime()) ? "" : d.toLocaleDateString("pt-BR");
}

/** Escolha de classificações: as sugeridas, as já usadas na biblioteca e uma nova digitada. */
function EscolhaClassificacoes({
  valor,
  opcoes,
  onChange,
  desabilitado,
}: {
  valor: string[];
  opcoes: string[];
  onChange: (v: string[]) => void;
  desabilitado?: boolean;
}) {
  const [nova, setNova] = useState("");
  const todas = Array.from(new Set([...opcoes, ...valor]));
  const alternar = (c: string) => onChange(valor.includes(c) ? valor.filter((x) => x !== c) : [...valor, c]);
  function acrescentar() {
    const t = nova.trim().replace(/\s+/g, " ");
    if (t && !valor.some((v) => v.toLowerCase() === t.toLowerCase())) onChange([...valor, t]);
    setNova("");
  }
  return (
    <div className="space-y-2">
      <div className="flex flex-wrap gap-1.5">
        {todas.map((c) => (
          <button
            key={c}
            type="button"
            disabled={desabilitado}
            onClick={() => alternar(c)}
            aria-pressed={valor.includes(c)}
            className={`rounded-full border px-2.5 py-0.5 text-xs transition ${
              valor.includes(c) ? "border-brand bg-brand text-white" : "border-line bg-paper text-ink hover:border-brand"
            }`}
          >
            {c}
          </button>
        ))}
      </div>
      <div className="flex max-w-sm gap-2">
        <input
          value={nova}
          onChange={(e) => setNova(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter") {
              e.preventDefault();
              acrescentar();
            }
          }}
          maxLength={60}
          placeholder="Outra classificação..."
          disabled={desabilitado}
          className={`${estilo.campo} py-1 text-xs`}
        />
        <button type="button" onClick={acrescentar} disabled={desabilitado || !nova.trim()} className={estilo.botaoSecundario}>
          Incluir
        </button>
      </div>
    </div>
  );
}

export function BibliotecaCadastros({ tipo: chaveTipo }: { tipo: string }) {
  const [tipo, setTipo] = useState<TipoCadastro | null>(null);
  const [erroTipo, setErroTipo] = useState<string | null>(null);

  // Envio para a biblioteca
  const [fila, setFila] = useState<File[]>([]);
  const [recusados, setRecusados] = useState<string[]>([]);
  const [colado, setColado] = useState("");
  const [classesEnvio, setClassesEnvio] = useState<string[]>([]);
  const [enviando, setEnviando] = useState<{ feitos: number; total: number } | null>(null);
  const [resultados, setResultados] = useState<ResultadoEnvio[]>([]);

  // Biblioteca
  const [busca, setBusca] = useState("");
  const [classe, setClasse] = useState("");
  const [coligadaFiltro, setColigadaFiltro] = useState("");
  const [coligadas, setColigadas] = useState<ContagemColigada[]>([]);
  const [itens, setItens] = useState<Item[]>([]);
  const [classes, setClasses] = useState<Classificacao[]>([]);
  const [semClasse, setSemClasse] = useState(0);
  const [total, setTotal] = useState(0);
  const [totalGeral, setTotalGeral] = useState(0);
  const [carregando, setCarregando] = useState(true);
  const [erro, setErro] = useState<string | null>(null);
  const [selecionados, setSelecionados] = useState<Set<number>>(new Set());
  const [aberto, setAberto] = useState<number | null>(null);
  const [jsons, setJsons] = useState<Record<number, Registro | null>>({});
  const [editando, setEditando] = useState<number | null>(null);
  const [edicao, setEdicao] = useState<{ descricao: string; classificacoes: string[] } | null>(null);
  const [salvando, setSalvando] = useState(false);
  const [excluindo, setExcluindo] = useState<number | null>(null);
  const [ocupado, setOcupado] = useState<string | null>(null);
  const idBusca = useRef(0);

  // Envio ao RM
  const [paraEnvio, setParaEnvio] = useState<Registro[] | undefined>(undefined);
  const envioRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    fetch("/api/cadastros/tipos")
      .then((r) => (r.ok ? r.json() : Promise.reject()))
      .then((lista: TipoCadastro[]) => {
        const t = lista.find((x) => x.chave === chaveTipo);
        if (t) setTipo(t);
        else setErroTipo("Biblioteca não encontrada.");
      })
      .catch(() => setErroTipo("Não foi possível carregar a biblioteca. Recarregue a página."));
  }, [chaveTipo]);

  const carregar = useCallback(async () => {
    const id = ++idBusca.current;
    setCarregando(true);
    try {
      const r = await fetch(
        `/api/cadastros/${chaveTipo}/listar?${new URLSearchParams({ q: busca, classificacao: classe, coligada: coligadaFiltro })}`,
      );
      if (!r.ok) throw new Error(await erroDaApi(r, "Não foi possível carregar a biblioteca."));
      const d = await r.json();
      if (id !== idBusca.current) return;
      setItens(d.registros ?? []);
      setClasses(d.classificacoes ?? []);
      setColigadas(d.coligadas ?? []);
      setSemClasse(d.sem_classificacao ?? 0);
      setTotal(d.total ?? 0);
      setTotalGeral(d.total_geral ?? 0);
      setErro(null);
    } catch (e) {
      if (id === idBusca.current) setErro(e instanceof Error ? e.message : "Não foi possível carregar a biblioteca.");
    } finally {
      if (id === idBusca.current) setCarregando(false);
    }
  }, [chaveTipo, busca, classe, coligadaFiltro]);

  useEffect(() => {
    const t = setTimeout(carregar, 250);
    return () => clearTimeout(t);
  }, [carregar]);

  const opcoesClasse = useMemo(
    () => Array.from(new Set([...(tipo?.sugestoes ?? []), ...classes.map((c) => c.nome)])),
    [tipo, classes],
  );

  /** Guarda em partes: a Vercel recusa corpo acima de ~4,5 MB e o site aceita até 2000 por chamada. */
  async function guardar(arquivo: string, registros: Registro[]): Promise<ResultadoEnvio> {
    const partes: ResultadoEnvio[] = [];
    for (const parte of emPartes(registros)) {
      const r = await fetch(`/api/cadastros/${chaveTipo}/enviar`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ arquivo, registros: parte, classificacoes: classesEnvio }),
      });
      if (!r.ok) {
        const msg = await erroDaApi(r, "Não foi possível guardar.");
        const ja = partes.reduce((n, p) => n + (p.adicionados?.length ?? 0), 0);
        throw new Error(ja ? `${msg} (${ja} registro(s) deste arquivo já tinham sido guardados)` : msg);
      }
      partes.push(await r.json());
    }
    return somar(arquivo, partes);
  }

  /** Guarda direto a resposta de um GET feito na seção 3 (com as classificações da seção 1). */
  async function guardarDoGet(registros: Registro[], origem: string): Promise<string> {
    const r = await guardar(origem, registros);
    setResultados([r]);
    await carregar();
    const novos = r.adicionados?.length ?? 0;
    const repetidos = r.repetidos?.length ?? 0;
    return (
      `${novos} registro(s) novo(s) na biblioteca` +
      (repetidos ? `, ${repetidos} já estavam lá` : "") +
      (classesEnvio.length ? ` · classificação: ${classesEnvio.join(", ")}` : " · sem classificação (classifique na seção 2)") +
      "."
    );
  }

  async function enviarTodos() {
    const fontes: { nome: string; ler: () => Promise<string> }[] = [
      ...fila.map((f) => ({ nome: f.name, ler: () => lerArquivoJson(f) })),
      ...(colado.trim() ? [{ nome: "colado", ler: async () => colado }] : []),
    ];
    if (!fontes.length) return;
    setEnviando({ feitos: 0, total: fontes.length });
    setResultados([]);
    const saida: ResultadoEnvio[] = [];
    // Um arquivo por vez (e em partes, se for grande): a Vercel recusa corpo acima de ~4,5 MB.
    for (const [i, f] of fontes.entries()) {
      try {
        const registros = lerRegistros(await f.ler());
        if (!registros.length) throw new Error("Nenhum registro no JSON.");
        saida.push(await guardar(f.nome, registros));
      } catch (e) {
        saida.push({ arquivo: f.nome, erro: e instanceof Error ? e.message : "Não foi possível guardar." });
      }
      setResultados([...saida]);
      setEnviando({ feitos: i + 1, total: fontes.length });
    }
    setEnviando(null);
    setFila([]);
    if (!saida.some((s) => s.arquivo === "colado" && s.erro)) setColado("");
    await carregar();
  }

  async function buscarRegistros(ids: number[]): Promise<Registro[]> {
    const r = await fetch(`/api/cadastros/${chaveTipo}/registros?${new URLSearchParams({ ids: ids.join(",") })}`);
    if (!r.ok) throw new Error(await erroDaApi(r, "Não foi possível buscar os registros."));
    return (await r.json()).registros ?? [];
  }

  async function levarParaEnvio(ids: number[]) {
    if (!ids.length) return;
    setOcupado("envio");
    setErro(null);
    try {
      setParaEnvio(await buscarRegistros(ids));
      setTimeout(() => envioRef.current?.scrollIntoView({ behavior: "smooth", block: "start" }), 50);
    } catch (e) {
      setErro(e instanceof Error ? e.message : "Não foi possível buscar os registros.");
    } finally {
      setOcupado(null);
    }
  }

  async function baixar(ids: number[]) {
    if (!ids.length) return;
    setOcupado("baixar");
    setErro(null);
    try {
      const regs = await buscarRegistros(ids);
      baixarBlob(new Blob([textoEnvelope(regs)], { type: "application/json;charset=utf-8" }), `${chaveTipo}.json`);
    } catch (e) {
      setErro(e instanceof Error ? e.message : "Não foi possível baixar.");
    } finally {
      setOcupado(null);
    }
  }

  async function alternarJson(it: Item) {
    if (aberto === it.id) return setAberto(null);
    setAberto(it.id);
    if (jsons[it.id] !== undefined) return;
    try {
      const r = await fetch(`/api/cadastros/${chaveTipo}/${it.id}`);
      if (!r.ok) throw new Error();
      const d = await r.json();
      setJsons((x) => ({ ...x, [it.id]: d.registro }));
    } catch {
      setJsons((x) => ({ ...x, [it.id]: null }));
    }
  }

  function abrirEdicao(it: Item) {
    if (editando === it.id) return setEditando(null);
    setEditando(it.id);
    setEdicao({ descricao: it.descricao, classificacoes: it.classificacoes });
  }

  async function salvarEdicao(it: Item) {
    if (!edicao) return;
    setSalvando(true);
    setErro(null);
    try {
      const r = await fetch(`/api/cadastros/${chaveTipo}/${it.id}`, {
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

  async function excluir(it: Item) {
    const rotulo = `${tipo?.singular ?? "registro"} ${it.codigo}${it.nome ? ` - ${it.nome}` : ""}`;
    if (!window.confirm(`Excluir ${rotulo}?\n\nEle some da biblioteca de todo mundo (a exclusão fica registrada e pode ser desfeita por quem administra o banco).`))
      return;
    setExcluindo(it.id);
    try {
      const r = await fetch(`/api/cadastros/${chaveTipo}/${it.id}`, { method: "DELETE" });
      if (!r.ok) throw new Error(await erroDaApi(r, "Não foi possível excluir."));
      setSelecionados((s) => {
        const n = new Set(s);
        n.delete(it.id);
        return n;
      });
      await carregar();
    } catch (e) {
      setErro(e instanceof Error ? e.message : "Não foi possível excluir.");
    } finally {
      setExcluindo(null);
    }
  }

  function alternarSelecao(id: number) {
    setSelecionados((s) => {
      const n = new Set(s);
      if (n.has(id)) n.delete(id);
      else n.add(id);
      return n;
    });
  }

  const todosVisiveisMarcados = itens.length > 0 && itens.every((i) => selecionados.has(i.id));
  const resumo = useMemo(
    () => ({
      novos: resultados.reduce((s, r) => s + (r.adicionados?.length ?? 0), 0),
      repetidos: resultados.reduce((s, r) => s + (r.repetidos?.length ?? 0), 0),
      limpos: resultados.reduce((s, r) => s + (r.campos_limpos ?? 0), 0),
      erros: resultados.filter((r) => r.erro).length,
    }),
    [resultados],
  );

  if (erroTipo) {
    return (
      <PaginaFerramenta titulo="Biblioteca de cadastros">
        <Aviso tipo="erro">{erroTipo}</Aviso>
      </PaginaFerramenta>
    );
  }

  const modulo = tipo ? POR_CHAVE[tipo.modulo] : null;
  const plural = tipo?.titulo.toLowerCase() ?? "registros";
  const qtdFontes = fila.length + (colado.trim() ? 1 : 0);

  return (
    <PaginaFerramenta
      titulo={tipo ? `${tipo.titulo} — ${modulo?.nome ?? ""}` : "Carregando..."}
      selo={tipo ? `biblioteca de JSON · ${tipo.tabela || tipo.dataserver}` : undefined}
      voltarPara={modulo ? { href: `/modulos/${modulo.chave}`, rotulo: modulo.nome } : null}
      descricao={
        <>
          Guarde os cadastros de {plural} no formato JSON do RM, classifique cada um e leve vários de uma vez para outra base:
          o envio faz <strong>um POST por registro</strong>, pela sua máquina (conector).
        </>
      }
    >
      <div className="space-y-6">
        <Secao
          numero={1}
          titulo={`Subir ${plural}`}
          descricao={
            <>
              Use o JSON que o RM devolve num GET do DataServer
              {tipo?.dataserver ? (
                <>
                  {" "}
                  (<code>{tipo.dataserver}</code>)
                </>
              ) : null}
              : envelope com <code>data</code>, lista ou um registro só. Suba vários arquivos de uma vez, ou faça o GET na
              seção 3 e clique em <strong>Guardar na biblioteca</strong>. Antes de guardar saem os campos de auditoria
              (<code>RECCREATEDBY</code>...) e e-mails; o mesmo registro enviado de novo não duplica.
            </>
          }
        >
          <div className="mb-4">
            <p className={`${estilo.rotulo} mb-1.5`}>Classificação dos registros enviados (opcional; dá para mudar depois)</p>
            <EscolhaClassificacoes valor={classesEnvio} opcoes={opcoesClasse} onChange={setClassesEnvio} desabilitado={!!enviando} />
          </div>
          <AreaArquivos
            extensoes={[".json"]}
            titulo={
              fila.length
                ? `${fila.length} arquivo(s) na lista -- arraste ou clique para acrescentar mais`
                : "Arraste os arquivos .json aqui ou clique para escolher (vários de uma vez)"
            }
            dica="Um ou vários arquivos de uma vez; os grandes vão em partes"
            desabilitado={!!enviando}
            onArquivos={(aceitos, fora) => {
              // Soma à lista (escolher de novo não apaga o que já estava); o mesmo arquivo não repete.
              setFila((atual) => {
                const vistos = new Set(atual.map(chaveArquivo));
                return [...atual, ...aceitos.filter((f) => !vistos.has(chaveArquivo(f)) && vistos.add(chaveArquivo(f)))];
              });
              setRecusados(fora);
              setResultados([]);
            }}
          />
          {recusados.length > 0 && (
            <Aviso tipo="atencao" className="mt-3">
              Ignorei o que não é .json: {recusados.join(", ")}.
            </Aviso>
          )}
          <details className="mt-3">
            <summary className="cursor-pointer text-xs text-muted">Ou cole o JSON aqui</summary>
            <textarea
              value={colado}
              onChange={(e) => setColado(e.target.value)}
              rows={6}
              spellCheck={false}
              placeholder='{"messages": [], "length": 2, "data": [ {...}, {...} ]}'
              className={`${estilo.campo} mt-2 font-mono text-xs`}
              disabled={!!enviando}
            />
          </details>
          {qtdFontes > 0 && !enviando && (
            <div className="mt-3 flex flex-wrap items-center gap-3">
              <ul className="flex min-w-0 flex-1 flex-wrap gap-1.5 text-xs">
                {fila.map((f) => (
                  <li
                    key={chaveArquivo(f)}
                    className="flex items-center gap-1 rounded-full border border-line py-0.5 pl-2 pr-1 font-mono text-muted"
                  >
                    {f.name}
                    <button
                      onClick={() => setFila((atual) => atual.filter((x) => chaveArquivo(x) !== chaveArquivo(f)))}
                      className="rounded-full px-1 hover:bg-red-100 hover:text-red-700 dark:hover:bg-red-950"
                      aria-label={`Tirar ${f.name} da lista`}
                    >
                      ×
                    </button>
                  </li>
                ))}
                {fila.length > 1 && (
                  <li>
                    <button onClick={() => setFila([])} className="px-1 text-muted underline hover:text-ink">
                      limpar lista
                    </button>
                  </li>
                )}
                {colado.trim() && <li className="rounded-full border border-line px-2 py-0.5 text-muted">JSON colado</li>}
              </ul>
              <button onClick={enviarTodos} className={estilo.botao}>
                Guardar na biblioteca
              </button>
            </div>
          )}
          {enviando && (
            <div className="mt-4">
              <BarraProgresso feitos={enviando.feitos} total={enviando.total} rotulo="Lendo e guardando..." />
            </div>
          )}
          {resultados.length > 0 && !enviando && (
            <div className="mt-4 space-y-2">
              <Aviso tipo={resumo.erros ? "atencao" : "sucesso"}>
                <strong>{resumo.novos}</strong> registro(s) novo(s) na biblioteca
                {resumo.repetidos > 0 && <>, {resumo.repetidos} já estavam lá</>}
                {resumo.erros > 0 && <>, {resumo.erros} com erro</>}
                {resumo.limpos > 0 && <> · {resumo.limpos} campo(s) de auditoria/e-mail retirados</>}.
              </Aviso>
              <ul className="divide-y divide-line rounded-lg border border-line text-xs">
                {resultados.map((r, i) => (
                  <li key={r.arquivo + i} className="flex flex-wrap items-center gap-2 px-3 py-2">
                    <span className="font-mono text-ink">{r.arquivo}</span>
                    {r.erro ? (
                      <span className="text-red-700 dark:text-red-300">{r.erro}</span>
                    ) : (
                      <span className="text-muted">
                        {r.adicionados?.length ?? 0} novo(s)
                        {r.repetidos?.length ? `, ${r.repetidos.length} repetido(s)` : ""}
                        {r.recusados?.length ? `, ${r.recusados.length} grande(s) demais` : ""}
                        {r.adicionados && r.adicionados.length > 0 && r.adicionados.length <= 8 && (
                          <> · {r.adicionados.map((a) => a.codigo).join(", ")}</>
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
          titulo="Encontrar e escolher"
          descricao="Pesquise pelo código, nome, descrição ou classificação (sem acento). Marque os que quer levar e clique em Levar para o envio, ou baixe o JSON."
          direita={<Selo tipo="neutro">{totalGeral} na biblioteca</Selo>}
        >
          <input
            value={busca}
            onChange={(e) => setBusca(e.target.value)}
            placeholder="Pesquisar..."
            className={estilo.campo}
            aria-label={`Pesquisar ${plural}`}
          />
          {(coligadas.length > 1 || coligadaFiltro) && (
            <div className="mt-3 flex flex-wrap items-center gap-2" role="group" aria-label="Filtrar por coligada">
              <span className={estilo.rotulo}>Coligada:</span>
              {[
                { valor: "", rotulo: "Todas", n: undefined as number | undefined },
                ...coligadas.map((c) => ({
                  valor: c.coligada === null ? SEM : String(c.coligada),
                  rotulo: c.coligada === null ? "Sem coligada" : String(c.coligada),
                  n: c.total,
                })),
              ].map((c) => (
                <button
                  key={c.valor || "todas"}
                  onClick={() => setColigadaFiltro(c.valor)}
                  aria-pressed={coligadaFiltro === c.valor}
                  className={`rounded-full border px-3 py-1 text-xs transition ${
                    coligadaFiltro === c.valor ? "border-brand bg-brand text-white" : "border-line bg-paper text-ink hover:border-brand"
                  }`}
                >
                  {c.rotulo}
                  {c.n !== undefined && <span className="opacity-70"> ({c.n})</span>}
                </button>
              ))}
            </div>
          )}
          {(classes.length > 0 || semClasse > 0) && (
            <div className="mt-3 flex flex-wrap gap-2" role="group" aria-label="Filtrar por classificação">
              {[
                { valor: "", rotulo: "Todas", n: undefined as number | undefined },
                ...classes.map((c) => ({ valor: c.nome, rotulo: c.nome, n: c.total })),
                ...(semClasse ? [{ valor: SEM, rotulo: "Sem classificação", n: semClasse }] : []),
              ].map((c) => (
                <button
                  key={c.valor || "todas"}
                  onClick={() => setClasse(c.valor)}
                  className={`rounded-full border px-3 py-1 text-xs transition ${
                    classe === c.valor ? "border-brand bg-brand text-white" : "border-line bg-paper text-ink hover:border-brand"
                  }`}
                >
                  {c.rotulo}
                  {c.n !== undefined && <span className="opacity-70"> ({c.n})</span>}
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
                checked={todosVisiveisMarcados}
                disabled={!itens.length}
                onChange={() =>
                  setSelecionados((s) => {
                    const n = new Set(s);
                    itens.forEach((i) => (todosVisiveisMarcados ? n.delete(i.id) : n.add(i.id)));
                    return n;
                  })
                }
              />
              Marcar os exibidos
            </label>
            <span className="text-muted">
              {selecionados.size} marcado(s) · {total} encontrado(s)
              {total > itens.length && ` (mostrando ${itens.length}: refine a pesquisa)`}
            </span>
            <span className="ml-auto flex flex-wrap gap-2">
              {selecionados.size > 0 && (
                <button onClick={() => setSelecionados(new Set())} className={estilo.botaoSecundario}>
                  Limpar seleção
                </button>
              )}
              <button
                onClick={() => baixar(Array.from(selecionados))}
                disabled={!selecionados.size || ocupado !== null}
                className={estilo.botaoSecundario}
              >
                {ocupado === "baixar" ? "Montando..." : "Baixar JSON"}
              </button>
              <button
                onClick={() => levarParaEnvio(Array.from(selecionados))}
                disabled={!selecionados.size || ocupado !== null}
                className={estilo.botao}
              >
                {ocupado === "envio" ? "Buscando..." : `Levar para o envio (${selecionados.size})`}
              </button>
            </span>
          </div>

          <div className="mt-3 divide-y divide-line rounded-lg border border-line">
            {carregando && itens.length === 0 && <p className="px-4 py-8 text-center text-sm text-muted">Carregando...</p>}
            {!carregando && itens.length === 0 && (
              <p className="px-4 py-8 text-center text-sm text-muted">
                {totalGeral === 0 ? "A biblioteca ainda está vazia: suba o primeiro JSON acima." : "Nada encontrado com esse filtro."}
              </p>
            )}
            {itens.map((it) => (
              <div key={it.id} className={`px-3 py-2.5 ${selecionados.has(it.id) ? "bg-brand/5" : ""}`}>
                <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
                  <input
                    type="checkbox"
                    checked={selecionados.has(it.id)}
                    onChange={() => alternarSelecao(it.id)}
                    aria-label={`Marcar ${it.codigo}`}
                  />
                  <span className="min-w-[5rem] font-mono text-sm font-bold text-ink">{it.codigo || "?"}</span>
                  <span className="min-w-0 flex-1">
                    <span className="block text-sm text-ink">{it.nome || <em className="text-muted">sem descrição no RM</em>}</span>
                    {it.descricao && <span className="block text-xs text-muted">{it.descricao}</span>}
                  </span>
                  <span className="flex flex-wrap items-center gap-1.5">
                    {it.classificacoes.map((c) => (
                      <span key={c} className="rounded-full bg-brand/15 px-2 py-0.5 text-[11px] font-medium text-brand-light">
                        {c}
                      </span>
                    ))}
                    {it.codcoligada !== null && <Selo tipo="neutro">colig. {it.codcoligada}</Selo>}
                  </span>
                  <span className="flex gap-1.5">
                    <button onClick={() => alternarJson(it)} aria-expanded={aberto === it.id} className={estilo.botaoSecundario}>
                      {aberto === it.id ? "Ocultar" : "Ver JSON"}
                    </button>
                    <button onClick={() => abrirEdicao(it)} aria-expanded={editando === it.id} className={estilo.botaoSecundario}>
                      {editando === it.id ? "Fechar" : "Classificar"}
                    </button>
                    <button
                      onClick={() => excluir(it)}
                      disabled={excluindo === it.id}
                      className={`${estilo.botaoSecundario} hover:border-red-400 hover:text-red-600`}
                      aria-label={`Excluir ${it.codigo}`}
                    >
                      {excluindo === it.id ? "..." : "Excluir"}
                    </button>
                  </span>
                </div>
                {editando === it.id && edicao && (
                  <div className="mt-2 space-y-3 rounded-lg border border-line bg-paper p-3">
                    <div>
                      <p className={`${estilo.rotulo} mb-1.5`}>Classificações</p>
                      <EscolhaClassificacoes
                        valor={edicao.classificacoes}
                        opcoes={opcoesClasse}
                        onChange={(v) => setEdicao({ ...edicao, classificacoes: v })}
                      />
                    </div>
                    <label className="block space-y-1">
                      <span className={estilo.rotulo}>Descrição (para que serve, em que cliente/cenário é usado)</span>
                      <textarea
                        value={edicao.descricao}
                        onChange={(e) => setEdicao({ ...edicao, descricao: e.target.value })}
                        rows={2}
                        maxLength={2000}
                        className={estilo.campo}
                      />
                    </label>
                    <div className="flex gap-2">
                      <button onClick={() => salvarEdicao(it)} disabled={salvando} className={estilo.botao}>
                        {salvando ? "Salvando..." : "Salvar"}
                      </button>
                      <button onClick={() => setEditando(null)} className={estilo.botaoSecundario}>
                        Cancelar
                      </button>
                    </div>
                  </div>
                )}
                {aberto === it.id && (
                  <div className="mt-2 space-y-2 rounded-lg border border-line bg-paper p-3 text-xs">
                    <p className="text-muted">
                      Enviado em {dataCurta(it.criado_em)} · origem <span className="font-mono">{it.arquivo_origem}</span>
                    </p>
                    {jsons[it.id] === undefined ? (
                      <p className="text-muted">Carregando...</p>
                    ) : jsons[it.id] === null ? (
                      <p className="text-red-700 dark:text-red-300">Não foi possível carregar o JSON.</p>
                    ) : (
                      <pre className="max-h-72 overflow-auto rounded-md border border-line bg-surface p-3 font-mono text-[12px] leading-relaxed text-ink">
                        {JSON.stringify(jsons[it.id], null, 2)}
                      </pre>
                    )}
                  </div>
                )}
              </div>
            ))}
          </div>
        </Secao>

        <div ref={envioRef} className="scroll-mt-6">
          <Secao
            numero={3}
            titulo="Enviar ao RM em massa"
            descricao={
              <>
                Os registros levados da biblioteca entram no <em>Corpo</em>: escolha a base de destino e envie. É um POST por
                registro; o que já existir é pulado (ou alterado, em <em>Opções de envio</em>). Antes de enviar, use{" "}
                <strong>Ajustar os registros</strong> (tirar campos, valor igual em todos, filtrar) e{" "}
                <strong>Trocar para a coligada</strong> para deixar o JSON no ponto da base de destino. Também serve para
                puxar (GET) de uma base e guardar direto na biblioteca.
              </>
            }
          >
            {tipo && (
              <>
                {!tipo.dataserver_confirmado && (
                  <Aviso tipo="atencao" className="mb-4">
                    Confira o nome do DataServer de {tipo.titulo.toLowerCase()} ({tipo.tabela}) no seu RM
                    {tipo.dataserver ? (
                      <>
                        {" "}
                        (sugestão: <code>{tipo.dataserver}</code>)
                      </>
                    ) : null}
                    : ele ainda não foi validado numa base real. A tela lembra o nome que você usar.
                  </Aviso>
                )}
                {tipo.dataserver_confirmado && !tipo.campo_chave && (
                  <Aviso tipo="info" className="mb-4">
                    O campo chave de {tipo.titulo.toLowerCase()} fica vazio: o envio usa o <code>id</code> que o GET do RM devolve
                    para saber se o registro já existe. Se souber os campos da chave (ex.: <code>CODCOLIGADA,CODIGO</code>),
                    informe em <em>Campo chave</em>; a tela lembra.
                  </Aviso>
                )}
                <PostmanRm
                  dataserverPadrao={tipo.dataserver}
                  campoChavePadrao={tipo.campo_chave}
                  camposNaoEnviar={["RECCREATEDBY", "RECCREATEDON", "RECMODIFIEDBY", "RECMODIFIEDON"]}
                  registrosIniciais={paraEnvio}
                  metodoInicial="POST"
                  permitirTrocarColigada
                  lembrarComo={`cadastro-${tipo.chave}`}
                  nomeArquivo={tipo.chave}
                  guardarResposta={{ rotulo: "Guardar na biblioteca", guardar: guardarDoGet }}
                  coligadaPadrao={tipo.coligada ?? "1"}
                />
              </>
            )}
          </Secao>
        </div>
      </div>
    </PaginaFerramenta>
  );
}
