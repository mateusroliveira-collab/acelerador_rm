"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { AreaArquivos, Aviso, PaginaFerramenta, Secao, Selo, erroDaApi, estilo } from "../../components/ui";
import { POR_CHAVE, type ChaveModulo } from "../../lib/modulos";

type Nivel = "erro" | "atencao" | "info";
type Ponto = { nivel: Nivel; titulo: string; detalhe: string; secao: string | null };
type SecaoResultado = {
  chave: string;
  titulo: string;
  obrigatoria: boolean;
  encontrada: boolean;
  titulo_no_documento: string | null;
  vazia: boolean;
  explicacao: string;
  parametros: { chave: string; nome: string; categoria: string }[];
};
type Bloco =
  | { titulo: string; tipo: "campos"; campos: { rotulo: string; valor: string }[]; nota?: string }
  | { titulo: string; tipo: "tabela"; colunas: string[]; linhas: string[][]; nota?: string }
  | { titulo: string; tipo: "lista"; itens: string[]; nota?: string };
type ItemEscopo = { item: string; nome: string; descricao: string; opcao: string; escopo: string };
type Resultado = {
  modulo: string;
  produto: string;
  documento: { produto_declarado: string | null; paginas: number | null; titulos: number; dados_gerais_preenchidos?: boolean };
  resumo: {
    secoes_encontradas: number;
    secoes_esperadas: number;
    obrigatorias_ausentes: number;
    erros: number;
    atencoes: number;
    infos: number;
    itens_de_escopo: number;
  };
  secoes: SecaoResultado[];
  dados: Bloco[];
  escopo: ItemEscopo[];
  pontos: Ponto[];
};
type Referencia = {
  produto: string;
  secoes: { chave: string; titulo: string; obrigatoria: boolean; explicacao: string }[];
  o_que_confere: string;
};

const ROTULO_NIVEL: Record<Nivel, string> = { erro: "Corrigir", atencao: "Confirmar", info: "Observação" };
const AVISO_NIVEL = { erro: "erro", atencao: "atencao", info: "info" } as const;

function textoDosPontos(r: Resultado): string {
  const linhas = [`MIT 041 — ${r.produto}: pontos a resolver`, ""];
  for (const nivel of ["erro", "atencao", "info"] as Nivel[]) {
    const lista = r.pontos.filter((p) => p.nivel === nivel);
    if (!lista.length) continue;
    linhas.push(`${ROTULO_NIVEL[nivel]} (${lista.length}):`);
    for (const p of lista) linhas.push(`- ${p.titulo}${p.secao ? ` [${p.secao}]` : ""}${p.detalhe ? `: ${p.detalhe}` : ""}`);
    linhas.push("");
  }
  return linhas.join("\n");
}

function TabelaDados({ b }: { b: Extract<Bloco, { tipo: "tabela" }> }) {
  const [todas, setTodas] = useState(false);
  const linhas = todas ? b.linhas : b.linhas.slice(0, 12);
  return (
    <div>
      <div className="max-h-[28rem] overflow-auto rounded-lg border border-line">
        <table className="w-full border-collapse text-xs">
          <thead className="sticky top-0 bg-paper">
            <tr>
              {b.colunas.map((c) => (
                <th key={c} className="border-b border-line px-2 py-1.5 text-left font-semibold text-muted">
                  {c}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {linhas.map((l, i) => (
              <tr key={i} className="border-t border-line/60">
                {b.colunas.map((_, j) => (
                  <td key={j} className="px-2 py-1 align-top text-ink">
                    {l[j] ?? ""}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {b.linhas.length > 12 && (
        <button onClick={() => setTodas(!todas)} className={`${estilo.botaoSecundario} mt-2`}>
          {todas ? "Mostrar menos" : `Mostrar as ${b.linhas.length} linhas`}
        </button>
      )}
    </div>
  );
}

export function Interpretador({ chave }: { chave: ChaveModulo }) {
  const m = POR_CHAVE[chave];
  const [modo, setModo] = useState<"pdf" | "texto">("pdf");
  const [arquivo, setArquivo] = useState<File | null>(null);
  const [texto, setTexto] = useState("");
  const [lendo, setLendo] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const [resultado, setResultado] = useState<Resultado | null>(null);
  const [referencia, setReferencia] = useState<Referencia | null>(null);
  const [copiado, setCopiado] = useState(false);

  useEffect(() => {
    fetch(`/api/backoffice/${chave}/referencia`)
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => d && setReferencia(d))
      .catch(() => undefined);
  }, [chave]);

  async function interpretar() {
    setLendo(true);
    setErro(null);
    setResultado(null);
    try {
      let r: Response;
      if (modo === "pdf") {
        if (!arquivo) return;
        const corpo = new FormData();
        corpo.append("arquivo", arquivo);
        r = await fetch(`/api/backoffice/${chave}/interpretar-pdf`, { method: "POST", body: corpo });
      } else {
        r = await fetch(`/api/backoffice/${chave}/interpretar`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ texto }),
        });
      }
      if (!r.ok) throw new Error(await erroDaApi(r, "Não foi possível interpretar a MIT."));
      setResultado(await r.json());
    } catch (e) {
      setErro(e instanceof Error ? e.message : "Não foi possível interpretar a MIT.");
    } finally {
      setLendo(false);
    }
  }

  async function copiarPontos() {
    if (!resultado) return;
    try {
      await navigator.clipboard.writeText(textoDosPontos(resultado));
      setCopiado(true);
      setTimeout(() => setCopiado(false), 2000);
    } catch {
      setErro("Não foi possível copiar (o navegador bloqueou a área de transferência).");
    }
  }

  const pronto = modo === "pdf" ? !!arquivo : texto.trim().length > 50;
  const r = resultado;

  return (
    <PaginaFerramenta
      titulo={`Interpretador MIT 041 — ${m.nome}`}
      selo={m.produto}
      voltarPara={{ href: `/modulos/${chave}`, rotulo: m.nome }}
      descricao={
        <>
          Envie a MIT 041 do {m.produto.replace("TOTVS ", "")}. O interpretador deste módulo confere as seções que a MIT
          precisa ter, extrai as definições (máscaras, cadastros, regras) e aponta o que está inconsistente, faltando ou
          esquecido do modelo. A MIT é lida na hora e não fica guardada.
        </>
      }
    >
      <div className="space-y-6">
        <Secao numero={1} titulo="Enviar a MIT 041" descricao="PDF exportado do Word (com texto, não digitalizado) ou o texto colado.">
          <div className="mb-3 flex gap-1.5" role="tablist">
            {(["pdf", "texto"] as const).map((x) => (
              <button
                key={x}
                role="tab"
                aria-selected={modo === x}
                onClick={() => setModo(x)}
                className={`rounded-full border px-3 py-1 text-xs font-medium transition ${modo === x ? "border-brand bg-brand text-white" : "border-line text-ink hover:border-brand"}`}
              >
                {x === "pdf" ? "PDF" : "Colar texto"}
              </button>
            ))}
          </div>
          {modo === "pdf" ? (
            <AreaArquivos
              extensoes={[".pdf"]}
              multiplo={false}
              titulo={arquivo ? `${arquivo.name} -- clique para trocar` : "Arraste o PDF da MIT 041 aqui ou clique para escolher"}
              dica="Um arquivo .pdf, até 15 MB"
              desabilitado={lendo}
              onArquivos={(aceitos, fora) => {
                setArquivo(aceitos[0] ?? null);
                setErro(fora.length ? `"${fora[0]}" não é PDF.` : null);
              }}
            />
          ) : (
            <textarea
              value={texto}
              onChange={(e) => setTexto(e.target.value)}
              rows={10}
              placeholder={"Cole aqui o texto da MIT 041 (do sumário até a aprovação)..."}
              className={`${estilo.campo} font-mono text-xs`}
            />
          )}
          <div className="mt-3 flex items-center gap-3">
            <button onClick={interpretar} disabled={!pronto || lendo} className={estilo.botao}>
              {lendo ? "Lendo a MIT..." : "Interpretar"}
            </button>
            {lendo && <span className="text-xs text-muted">PDFs grandes levam alguns segundos (as tabelas são lidas uma a uma).</span>}
          </div>
          {erro && (
            <Aviso tipo="erro" className="mt-3">
              {erro}
            </Aviso>
          )}
        </Secao>

        {!r && referencia && (
          <Secao titulo="O que este interpretador confere" descricao={referencia.o_que_confere}>
            <ul className="grid gap-1.5 text-xs sm:grid-cols-2">
              {referencia.secoes.map((s) => (
                <li key={s.chave} className="rounded-lg border border-line bg-paper px-3 py-2">
                  <span className="font-medium text-ink">{s.titulo}</span>
                  {s.obrigatoria && <span className="ml-2 text-[10px] uppercase text-brand-light">obrigatória</span>}
                  {s.explicacao && <span className="block text-muted">{s.explicacao}</span>}
                </li>
              ))}
            </ul>
          </Secao>
        )}

        {r && (
          <>
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
              {[
                { rotulo: "Seções encontradas", valor: `${r.resumo.secoes_encontradas}/${r.resumo.secoes_esperadas}`, cor: "text-ink" },
                { rotulo: "Corrigir", valor: r.resumo.erros, cor: "text-red-600 dark:text-red-300" },
                { rotulo: "Confirmar", valor: r.resumo.atencoes, cor: "text-amber-600 dark:text-amber-300" },
                { rotulo: "Observações", valor: r.resumo.infos, cor: "text-brand-light" },
                { rotulo: "Itens de escopo", valor: r.resumo.itens_de_escopo, cor: "text-ink" },
              ].map((x) => (
                <div key={x.rotulo} className="rounded-xl border border-line bg-surface px-4 py-3 shadow-sm">
                  <p className={`font-display text-2xl font-bold ${x.cor}`}>{x.valor}</p>
                  <p className="text-xs text-muted">{x.rotulo}</p>
                </div>
              ))}
            </div>
            <p className="text-xs text-muted">
              Produto na MIT: <strong className="text-ink">{r.documento.produto_declarado ?? "não informado"}</strong>
              {r.documento.paginas ? ` · ${r.documento.paginas} páginas` : ""} · {r.documento.titulos} títulos lidos
            </p>

            <Secao
              numero={2}
              titulo="Pontos a resolver"
              descricao="Corrigir: inconsistência no documento. Confirmar: falta informação ou precisa validar com o cliente. Observação: vale conferir na parametrização."
              direita={
                r.pontos.length > 0 && (
                  <button onClick={copiarPontos} className={estilo.botaoSecundario}>
                    {copiado ? "Copiado" : "Copiar pontos"}
                  </button>
                )
              }
            >
              {r.pontos.length === 0 ? (
                <Aviso tipo="sucesso">Nenhum ponto encontrado pelas regras do módulo.</Aviso>
              ) : (
                <ul className="space-y-2">
                  {r.pontos.map((p, i) => (
                    <li key={i}>
                      <Aviso tipo={AVISO_NIVEL[p.nivel]}>
                        <span className="mr-2 text-[10px] font-bold uppercase tracking-wide">{ROTULO_NIVEL[p.nivel]}</span>
                        <strong>{p.titulo}</strong>
                        {p.secao && <span className="ml-2 opacity-70">({p.secao})</span>}
                        {p.detalhe && <span className="mt-0.5 block">{p.detalhe}</span>}
                      </Aviso>
                    </li>
                  ))}
                </ul>
              )}
            </Secao>

            <Secao
              numero={3}
              titulo="Seções da MIT"
              descricao="O que a MIT de referência do módulo tem, se foi encontrado, e os arquivos da biblioteca de Parâmetros Gerais ligados a cada assunto."
            >
              <ul className="divide-y divide-line rounded-lg border border-line text-xs">
                {r.secoes.map((s) => (
                  <li key={s.chave} className="flex flex-wrap items-start gap-x-3 gap-y-1 px-3 py-2">
                    <span className="w-5 shrink-0 text-center">
                      {s.encontrada ? (
                        <span className="text-emerald-600 dark:text-emerald-300" aria-label="encontrada">✓</span>
                      ) : (
                        <span className={s.obrigatoria ? "text-red-600 dark:text-red-300" : "text-muted"} aria-label="não encontrada">
                          ✗
                        </span>
                      )}
                    </span>
                    <span className="min-w-[12rem] flex-1">
                      <span className="font-medium text-ink">{s.titulo}</span>
                      {s.obrigatoria && !s.encontrada && <Selo tipo="erro">obrigatória</Selo>}
                      {s.vazia && <Selo tipo="atencao">sem conteúdo</Selo>}
                      <span className="block text-muted">
                        {s.encontrada ? `No documento: ${s.titulo_no_documento}` : s.explicacao || "Não encontrada (opcional)."}
                      </span>
                    </span>
                    {s.parametros.length > 0 && (
                      <span className="flex flex-wrap gap-1">
                        {s.parametros.map((p) => (
                          <Link
                            key={p.chave}
                            href={`/parametros-gerais?modulo=${chave}&q=${encodeURIComponent(p.nome)}`}
                            title={`Parâmetros Gerais › ${p.categoria}`}
                            className="rounded-full border border-line px-2 py-0.5 text-[11px] text-brand-light transition hover:border-brand"
                          >
                            {p.nome}
                          </Link>
                        ))}
                      </span>
                    )}
                  </li>
                ))}
              </ul>
            </Secao>

            {r.dados.length > 0 && (
              <Secao numero={4} titulo="O que a MIT define" descricao="Extraído do documento pelas regras do módulo: confira antes de parametrizar.">
                <div className="space-y-5">
                  {r.dados.map((b) => (
                    <div key={b.titulo}>
                      <h3 className="mb-1.5 text-sm font-semibold text-ink">{b.titulo}</h3>
                      {b.tipo === "campos" && (
                        <dl className="grid gap-x-4 gap-y-1 text-xs sm:grid-cols-[14rem_1fr]">
                          {b.campos.map((c) => (
                            <div key={c.rotulo} className="contents">
                              <dt className="text-muted">{c.rotulo}</dt>
                              <dd className="text-ink">{c.valor}</dd>
                            </div>
                          ))}
                        </dl>
                      )}
                      {b.tipo === "tabela" && <TabelaDados b={b} />}
                      {b.tipo === "lista" && (
                        <ul className="flex flex-wrap gap-1.5 text-xs">
                          {b.itens.map((x) => (
                            <li key={x} className="rounded-full border border-line px-2 py-0.5 text-ink">
                              {x}
                            </li>
                          ))}
                        </ul>
                      )}
                      {b.nota && <p className="mt-1 text-[11px] text-muted">{b.nota}</p>}
                    </div>
                  ))}
                </div>
              </Secao>
            )}

            {r.escopo.length > 0 && (
              <Secao numero={5} titulo="Escopo dos processos" descricao="P = padrão, E = específico · S = no escopo, N = fora do escopo.">
                <TabelaDados
                  b={{
                    titulo: "Escopo",
                    tipo: "tabela",
                    colunas: ["Item", "Processo", "Descrição", "Opção", "Escopo"],
                    linhas: r.escopo.map((e) => [e.item, e.nome, e.descricao, e.opcao || "—", e.escopo || "—"]),
                  }}
                />
              </Secao>
            )}
          </>
        )}
      </div>
    </PaginaFerramenta>
  );
}
