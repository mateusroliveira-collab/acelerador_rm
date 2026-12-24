"use client";

import { useMemo, useRef, useState } from "react";
import { baixarBlob } from "../lib/download";
import { decodificarJson } from "../lib/registros";
import { XmlMovimento, avisosDaCarga, fluxoParaDepois, lerXmlMovimento, ordenarXmls } from "../lib/xmlMovimento";
import { Aviso, estilo } from "./ui";

type Lido = XmlMovimento & { chave: string; texto: string };

const chaveArquivo = (f: File) => `${f.name}|${f.size}|${f.lastModified}`;

/** Nome do arquivo baixado: a posição na ordem vem na frente, para a pasta ficar na ordem de importação. */
function nomeNaOrdem(posicao: number, x: XmlMovimento) {
  const partes = [String(posicao).padStart(3, "0"), x.codigo, x.nome].filter(Boolean).join(" - ");
  return `${partes.replace(/[\\/:*?"<>|]+/g, "-").replace(/\s+/g, " ").trim()}_LIMPO.xml`;
}

/**
 * Carga em lote de XMLs de tipo de movimento: o analista sobe os arquivos em qualquer ordem
 * e a tela mostra a ordem de importação no RM (pelo código), com avisos e o download de cada
 * XML higienizado. Nada é guardado: os arquivos ficam só nesta aba.
 */
export function CargaXmlsMovimento() {
  const [lidos, setLidos] = useState<Lido[]>([]);
  const [lendo, setLendo] = useState(false);
  const [arrastando, setArrastando] = useState(false);
  const [baixando, setBaixando] = useState<string | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [copiado, setCopiado] = useState(false);
  const entradaRef = useRef<HTMLInputElement>(null);

  const ordenados = useMemo(() => ordenarXmls(lidos) as Lido[], [lidos]);
  const avisos = useMemo(() => avisosDaCarga(ordenados), [ordenados]);
  const paraDepois = useMemo(() => fluxoParaDepois(ordenados), [ordenados]);
  const avisosPorArquivo = useMemo(() => {
    const m = new Map<string, string[]>();
    for (const a of avisos) m.set(a.arquivo, [...(m.get(a.arquivo) ?? []), a.texto]);
    return m;
  }, [avisos]);

  async function adicionar(arquivos: FileList | File[]) {
    const lista = [...arquivos].filter((f) => /\.xml$/i.test(f.name));
    const ignorados = [...arquivos].length - lista.length;
    setErro(ignorados ? `${ignorados} arquivo(s) sem extensão .xml ficaram de fora.` : null);
    if (!lista.length) return;
    setLendo(true);
    try {
      const novos: Lido[] = [];
      for (const f of lista) {
        const texto = decodificarJson(new Uint8Array(await f.arrayBuffer()));
        novos.push({ ...lerXmlMovimento(f.name, texto), chave: chaveArquivo(f), texto });
      }
      setLidos((atuais) => {
        const ja = new Set(atuais.map((x) => x.chave));
        return [...atuais, ...novos.filter((x) => !ja.has(x.chave))];
      });
    } finally {
      setLendo(false);
    }
  }

  async function baixarLimpo(x: Lido, posicao: number) {
    setBaixando(x.chave);
    setErro(null);
    try {
      const corpo = new FormData();
      // Vai sempre em UTF-8 (o arquivo original pode estar em UTF-16).
      corpo.append("arquivo", new File([x.texto], x.arquivo, { type: "application/xml" }));
      const r = await fetch("/api/xml/limpar-avulso", { method: "POST", body: corpo });
      if (!r.ok) {
        const dados = await r.json().catch(() => null);
        throw new Error(dados?.detail || `Não foi possível higienizar ${x.arquivo}.`);
      }
      baixarBlob(await r.blob(), nomeNaOrdem(posicao, x));
    } catch (e) {
      setErro(e instanceof Error ? e.message : `Não foi possível higienizar ${x.arquivo}.`);
    } finally {
      setBaixando(null);
    }
  }

  async function copiarLista() {
    const linhas = ordenados.map((x, i) =>
      [i + 1, x.codigo || "(sem código)", x.nome, x.arquivo, x.seguePara.join(", ")].join("\t")
    );
    await navigator.clipboard.writeText(["Ordem\tCódigo\tNome\tArquivo\tSegue para", ...linhas].join("\n"));
    setCopiado(true);
    setTimeout(() => setCopiado(false), 2000);
  }

  return (
    <div className="mt-8 rounded-lg border border-line bg-surface p-4">
      <h2 className="font-display text-sm font-bold text-ink">Carga em lote: ordem de importação dos XMLs</h2>
      <p className="mt-1 text-xs text-muted">
        Suba os XMLs de tipo de movimento em qualquer ordem: a lista sai ordenada pelo código (1.1.01, 1.1.02, ...,
        4.1.xx), na ordem para importar no RM. Cada XML baixa higienizado, com a posição no nome. Nada é guardado.
      </p>

      <div
        onDragOver={(e) => {
          e.preventDefault();
          setArrastando(true);
        }}
        onDragLeave={() => setArrastando(false)}
        onDrop={(e) => {
          e.preventDefault();
          setArrastando(false);
          adicionar(e.dataTransfer.files);
        }}
        onClick={() => entradaRef.current?.click()}
        className={`mt-3 cursor-pointer rounded-lg border-2 border-dashed p-4 text-center text-sm ${
          arrastando ? "border-brand bg-brand/5 text-ink" : "border-line text-muted"
        }`}
      >
        {lendo ? "Lendo os arquivos..." : "Arraste os XMLs aqui ou clique para escolher (vários de uma vez, quantas vezes quiser)"}
        <input
          ref={entradaRef}
          type="file"
          accept=".xml"
          multiple
          className="hidden"
          onChange={(e) => {
            if (e.target.files) adicionar(e.target.files);
            e.target.value = "";
          }}
        />
      </div>

      {erro && (
        <Aviso tipo="erro" className="mt-2">
          {erro}
        </Aviso>
      )}

      {ordenados.length > 0 && (
        <>
          <div className="mt-3 flex flex-wrap items-center gap-2 text-xs">
            <span className="text-ink">
              {ordenados.length} XML(s)
              {avisos.length > 0 && <span className="text-amber-700 dark:text-amber-300"> · {avisos.length} aviso(s)</span>}
            </span>
            <button type="button" onClick={copiarLista} className={estilo.botaoSecundario}>
              {copiado ? "Copiado!" : "Copiar a lista"}
            </button>
            <button type="button" onClick={() => setLidos([])} className={estilo.botaoSecundario}>
              Limpar a lista
            </button>
          </div>
          {paraDepois > 0 && (
            <p className="mt-2 text-xs text-muted">
              {paraDepois} movimento(s) seguem no fluxo para um código que vem depois na lista (o normal no RM, ex.: 1.1.01 →
              1.1.04). Se ao importar o RM recusar o vínculo com um movimento que ainda não existe, importe o de destino antes
              e repita.
            </p>
          )}
          <div className="mt-3 max-h-[32rem] overflow-auto rounded-lg border border-line">
            <table className="w-full text-left text-xs">
              <thead className="sticky top-0 bg-paper text-muted">
                <tr>
                  <th className="px-2 py-2">#</th>
                  <th className="px-2 py-2">Código</th>
                  <th className="px-2 py-2">Nome</th>
                  <th className="px-2 py-2">Segue para</th>
                  <th className="px-2 py-2"></th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {ordenados.map((x, i) => (
                  <tr key={x.chave} className="align-top">
                    <td className="px-2 py-2 font-mono text-muted">{i + 1}</td>
                    <td className="px-2 py-2 font-mono text-ink">{x.codigo || "—"}</td>
                    <td className="px-2 py-2">
                      <p className="text-ink">{x.nome || "—"}</p>
                      <p className="text-[11px] text-muted">{x.arquivo}</p>
                      {(avisosPorArquivo.get(x.arquivo) ?? []).map((t) => (
                        <p key={t} className="text-[11px] text-amber-700 dark:text-amber-300">
                          {t}
                        </p>
                      ))}
                    </td>
                    <td className="px-2 py-2 font-mono text-muted">{x.seguePara.join(", ") || "—"}</td>
                    <td className="px-2 py-2">
                      <div className="flex gap-1">
                        <button
                          type="button"
                          onClick={() => baixarLimpo(x, i + 1)}
                          disabled={!!x.erro || baixando !== null}
                          className={estilo.botaoSecundario}
                          title="Baixa este XML higienizado, com a posição na ordem no nome do arquivo"
                        >
                          {baixando === x.chave ? "..." : "Baixar limpo"}
                        </button>
                        <button
                          type="button"
                          onClick={() => setLidos((l) => l.filter((y) => y.chave !== x.chave))}
                          className="px-1 text-muted hover:text-ink"
                          aria-label={`Tirar ${x.arquivo} da lista`}
                        >
                          ×
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}
