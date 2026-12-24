/**
 * Carga em lote de XMLs de tipo de movimento: lê de cada arquivo o código
 * (CodTipoMovimento), o nome (NomeTipoMovimento) e para quais movimentos ele
 * segue no fluxo (TipoMovFaturamento), e ordena pelo código (1.1.01, 1.1.02, ...,
 * 1.1.10, ..., 4.1.xx) para importar no RM nessa ordem.
 *
 * Lido com expressões regulares (e não DOMParser) para funcionar igual no navegador e nos testes.
 */

export type XmlMovimento = {
  arquivo: string;
  codigo: string; // "" se não achou no XML nem no nome do arquivo
  codigoDoNomeDoArquivo: boolean; // o XML não tinha CodTipoMovimento: veio do nome do arquivo
  nome: string;
  seguePara: string[];
  erro?: string;
};

export type AvisoXml = { arquivo: string; texto: string };

const ENTIDADES: Record<string, string> = { "&lt;": "<", "&gt;": ">", "&amp;": "&", "&quot;": '"', "&apos;": "'" };

function desescapar(texto: string) {
  return texto
    .replace(/&#(\d+);/g, (_, n) => String.fromCodePoint(Number(n)))
    .replace(/&#x([0-9a-f]+);/gi, (_, n) => String.fromCodePoint(parseInt(n, 16)))
    .replace(/&(lt|gt|amp|quot|apos);/g, (e) => ENTIDADES[e]);
}

/** Conteúdo da propriedade `prop` ("" se vazia, null se não existe). */
function conteudoDe(xml: string, prop: string): string | null {
  const re = new RegExp(
    `<ClassProps>\\s*${prop}\\s*</ClassProps>\\s*<Conteudo\\b[^>]*?(?:/>|>([\\s\\S]*?)</Conteudo>)`,
    "i"
  );
  const m = re.exec(xml);
  if (!m) return null;
  return desescapar(m[1] ?? "").trim();
}

const RE_CODIGO = /^\s*(\d+(?:\.\d+)+)/;

/** Lê um XML de parâmetros de tipo de movimento do RM. */
export function lerXmlMovimento(arquivo: string, xml: string): XmlMovimento {
  const doArquivo = RE_CODIGO.exec(arquivo)?.[1] ?? "";
  if (!/<ClassProps>/i.test(xml)) {
    return {
      arquivo,
      codigo: doArquivo,
      codigoDoNomeDoArquivo: !!doArquivo,
      nome: "",
      seguePara: [],
      erro: "Não parece um XML de parâmetros de tipo de movimento do RM.",
    };
  }
  const codigo = conteudoDe(xml, "CodTipoMovimento") ?? "";
  const fluxo = conteudoDe(xml, "TipoMovFaturamento") ?? "";
  const seguePara = [...fluxo.matchAll(/<string>\s*([^<]+?)\s*<\/string>/g)].map((m) => m[1]);
  return {
    arquivo,
    codigo: codigo || doArquivo,
    codigoDoNomeDoArquivo: !codigo && !!doArquivo,
    nome: conteudoDe(xml, "NomeTipoMovimento") ?? "",
    seguePara: [...new Set(seguePara)],
  };
}

/** Compara códigos parte a parte, como números: 1.1.2 < 1.1.10 < 1.2.1. Sem código vai para o fim. */
export function compararCodigos(a: string, b: string): number {
  if (!a || !b) return a ? -1 : b ? 1 : 0;
  const pa = a.split(".");
  const pb = b.split(".");
  for (let i = 0; i < Math.max(pa.length, pb.length); i++) {
    const x = pa[i] ?? "";
    const y = pb[i] ?? "";
    const nx = Number(x);
    const ny = Number(y);
    const d = x !== "" && y !== "" && !Number.isNaN(nx) && !Number.isNaN(ny) ? nx - ny : x.localeCompare(y);
    if (d !== 0) return d;
  }
  return 0;
}

/** Ordena pelo código; empate (mesmo código), pelo nome do arquivo. */
export function ordenarXmls(itens: XmlMovimento[]): XmlMovimento[] {
  return [...itens].sort((a, b) => compararCodigos(a.codigo, b.codigo) || a.arquivo.localeCompare(b.arquivo));
}

/**
 * Avisos da lista já ordenada: sem código, código repetido, fluxo para movimento fora do lote.
 * (Fluxo para um código maior é o normal no RM: vai num resumo, `fluxoParaDepois`, não aqui.)
 */
export function avisosDaCarga(ordenados: XmlMovimento[]): AvisoXml[] {
  const avisos: AvisoXml[] = [];
  const posicao = new Map<string, number>();
  ordenados.forEach((x, i) => {
    if (x.codigo && !posicao.has(x.codigo)) posicao.set(x.codigo, i);
  });
  const vistos = new Map<string, string>();
  ordenados.forEach((x, i) => {
    if (x.erro) return avisos.push({ arquivo: x.arquivo, texto: x.erro });
    if (!x.codigo) avisos.push({ arquivo: x.arquivo, texto: "Sem código de movimento: foi para o fim da lista." });
    else if (x.codigoDoNomeDoArquivo)
      avisos.push({ arquivo: x.arquivo, texto: `O XML não traz o código; usado o do nome do arquivo (${x.codigo}).` });
    if (x.codigo && vistos.has(x.codigo))
      avisos.push({ arquivo: x.arquivo, texto: `Código ${x.codigo} repetido (também em "${vistos.get(x.codigo)}").` });
    else if (x.codigo) vistos.set(x.codigo, x.arquivo);
    const fora = x.seguePara.filter((c) => !posicao.has(c));
    if (fora.length)
      avisos.push({
        arquivo: x.arquivo,
        texto: `Segue no fluxo para ${fora.join(", ")}, que não está no lote: confira se já existe na base.`,
      });
  });
  return avisos;
}

/** Quantos movimentos seguem no fluxo para um que vem depois na lista ordenada. */
export function fluxoParaDepois(ordenados: XmlMovimento[]): number {
  const posicao = new Map<string, number>();
  ordenados.forEach((x, i) => {
    if (x.codigo && !posicao.has(x.codigo)) posicao.set(x.codigo, i);
  });
  return ordenados.filter((x, i) => x.seguePara.some((c) => (posicao.get(c) ?? -1) > i)).length;
}

/** Grupo do Dicionário de XMLs pelo código do movimento: "1.1.01" -> "1.1". "" se não der. */
export function grupoDoCodigo(codigo: string): string {
  const m = /^(\d+)\.(\d+)\./.exec(codigo.trim());
  return m ? `${Number(m[1])}.${Number(m[2])}` : "";
}
