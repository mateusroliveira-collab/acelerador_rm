/**
 * Registros do REST DataServer do RM, no formato que o GET devolve:
 *   {"messages": [], "length": N, "data": {...} | [...]}
 * Usado pelo "Postman facilitado" (PostmanRm) para ler, juntar, limpar e
 * enviar registros (um por chamada, como o REST do DataServer recebe).
 */

export type Registro = Record<string, unknown>;

export const SEPARADOR_CHAVE = "$_$"; // chave composta do RM: CODCOLIGADA$_$CODEVENTO = "1$_$1"

function ehObjeto(v: unknown): v is Registro {
  return typeof v === "object" && v !== null && !Array.isArray(v);
}

/**
 * Aceita o envelope do GET (data objeto ou lista), uma lista de registros ou
 * um registro só. Devolve sempre uma lista de registros.
 */
export function extrairRegistros(json: unknown): Registro[] {
  if (Array.isArray(json)) return json.filter(ehObjeto);
  if (!ehObjeto(json)) return [];
  if ("data" in json && ("messages" in json || "length" in json || Object.keys(json).length === 1)) {
    return extrairRegistros(json.data ?? []);
  }
  return [json];
}

/**
 * Objetos colados um depois do outro, sem colchetes: "{...},{...}" ou um por
 * linha (JSONL). Devolve null se o texto não for só isso.
 */
function objetosSoltos(texto: string): unknown[] | null {
  const partes: string[] = [];
  let profundidade = 0;
  let inicio = -1;
  let emTexto = false;
  let escape = false;
  for (let i = 0; i < texto.length; i++) {
    const c = texto[i];
    if (emTexto) {
      if (escape) escape = false;
      else if (c === "\\") escape = true;
      else if (c === '"') emTexto = false;
      continue;
    }
    if (profundidade === 0) {
      if (c === "{") {
        inicio = i;
        profundidade = 1;
      } else if (!/[\s,]/.test(c)) return null; // algo fora de um objeto
      continue;
    }
    if (c === '"') emTexto = true;
    else if (c === "{" || c === "[") profundidade++;
    else if (c === "}" || c === "]") {
      profundidade--;
      if (profundidade === 0) partes.push(texto.slice(inicio, i + 1));
    }
  }
  if (profundidade !== 0 || partes.length < 2) return null;
  try {
    return partes.map((p) => JSON.parse(p));
  } catch {
    return null;
  }
}

/**
 * Lê o texto do corpo: envelope do GET, lista, um registro, ou vários
 * registros soltos (separados por vírgula ou um por linha). Lança Error com
 * mensagem em português se não for JSON.
 */
export function lerRegistros(texto: string): Registro[] {
  if (!texto.trim()) return [];
  let json: unknown;
  try {
    json = JSON.parse(texto);
  } catch (e) {
    const soltos = objetosSoltos(texto);
    if (soltos) return extrairRegistros(soltos);
    const detalhe = e instanceof Error ? e.message : "";
    throw new Error(`O corpo não é um JSON válido. ${detalhe}`.trim());
  }
  return extrairRegistros(json);
}

/** Envelope igual ao do GET do RM. */
export function envelope(registros: Registro[]) {
  return { messages: [], length: registros.length, data: registros };
}

export function textoEnvelope(registros: Registro[]) {
  return JSON.stringify(envelope(registros), null, 2);
}

export type OpcoesLimpeza = {
  /** Tira campos null (num PUT, null apagaria o valor que está no RM). */
  removerNulos: boolean;
  /** Mantém "id" e "parent_id" (por padrão saem: o RM monta a chave pelos campos). */
  manterId: boolean;
  /** Campos que nunca vão no envio (ex.: SENHA, DATAULTIMOACESSO). */
  camposNaoEnviar: string[];
};

/** Prepara um registro para POST/PUT. Vale também para as tabelas filhas (listas). */
export function limparParaEnvio(reg: Registro, op: OpcoesLimpeza): Registro {
  const fora = new Set(op.camposNaoEnviar);
  if (!op.manterId) {
    fora.add("id");
    fora.add("parent_id");
  }
  const limpar = (valor: unknown): unknown => {
    if (Array.isArray(valor)) return valor.map(limpar);
    if (!ehObjeto(valor)) return valor;
    const saida: Registro = {};
    for (const [k, v] of Object.entries(valor)) {
      if (fora.has(k)) continue;
      if (v === null && op.removerNulos) continue;
      saida[k] = limpar(v);
    }
    return saida;
  };
  return limpar(reg) as Registro;
}

/** "CODCOLIGADA,CODEVENTO" -> ["CODCOLIGADA", "CODEVENTO"] */
export function camposDaChave(campoChave: string): string[] {
  return campoChave.split(",").map((c) => c.trim()).filter(Boolean);
}

/** Valor da chave para a URL ("1$_$1"); sem os campos, usa o "id" do GET. "" se não achar. */
export function chaveDoRegistro(reg: Registro, campoChave: string): string {
  const campos = camposDaChave(campoChave);
  if (campos.length > 0) {
    const valores = campos.map((c) => reg[c]);
    if (valores.every((v) => v !== null && v !== undefined && String(v).trim() !== "")) {
      return valores.map((v) => String(v).trim()).join(SEPARADOR_CHAVE);
    }
  }
  return typeof reg.id === "string" || typeof reg.id === "number" ? String(reg.id) : "";
}

/** Chave para usar no caminho: escapa o que precisa, mas mantém o $_$ do RM legível. */
export function chaveNaUrl(chave: string) {
  return encodeURIComponent(chave).replace(/%24/g, "$");
}

/**
 * Troca a coligada em todo o registro (pai e tabelas filhas), inclusive no
 * "id"/"parent_id" do GET. Opcionalmente troca também CODCOLCONTA (coligada
 * das contas contábeis).
 */
export function trocarColigada(reg: Registro, nova: number, tambemContas: boolean): Registro {
  const trocarId = (id: unknown, antiga: unknown) => {
    if (typeof id !== "string" || antiga === undefined) return id;
    const partes = id.split(SEPARADOR_CHAVE);
    if (partes[0] === String(antiga)) partes[0] = String(nova);
    return partes.join(SEPARADOR_CHAVE);
  };
  const trocar = (valor: unknown, coligadaPai?: unknown): unknown => {
    if (Array.isArray(valor)) return valor.map((v) => trocar(v, coligadaPai));
    if (!ehObjeto(valor)) return valor;
    const antiga = "CODCOLIGADA" in valor ? valor.CODCOLIGADA : coligadaPai;
    const saida: Registro = {};
    for (const [k, v] of Object.entries(valor)) {
      if (k === "CODCOLIGADA") saida[k] = nova;
      else if (k === "CODCOLCONTA" && tambemContas && v !== null) saida[k] = nova;
      else if (k === "id") saida[k] = trocarId(v, antiga);
      else if (k === "parent_id") saida[k] = trocarId(v, coligadaPai ?? antiga);
      else saida[k] = trocar(v, antiga);
    }
    return saida;
  };
  return trocar(reg) as Registro;
}

type MensagemRm = { code?: string; type?: string; detail?: string; message?: string };

const EXPLICACOES: Record<string, string> = {
  "0007":
    "O RM recusou por uma restrição do banco. Causas comuns: (1) o registro já existe -- use " +
    "\"Se já existir: pular\" ou \"alterar\"; (2) algum código ligado não existe nesta base (ex.: " +
    "CODACESSO, conta contábil, fórmula, coligada); (3) faltou um campo obrigatório.",
};

/** "Column 'NIVELESTOQUE' não permite valores nulls" / "Cannot insert the value NULL into column 'X'" */
const REGEX_NULO = /column\s+'(\w+)'\s+(?:não\s+permite|does\s+not\s+allow)|null\s+into\s+column\s+'(\w+)'/i;

/** Campos que o RM disse faltar ("é obrigatório" ou "não permite null") numa resposta ou erro. */
export function camposQueFaltaram(resposta: unknown): string[] {
  const texto = typeof resposta === "string" ? resposta : JSON.stringify(resposta ?? "");
  const achados = new Set<string>();
  const re = new RegExp(`${REGEX_NULO.source}|campo\\s+(\\w+)\\s+é\\s+obrigat`, "gi");
  for (const m of texto.matchAll(re)) {
    const campo = m[1] ?? m[2] ?? m[3];
    if (campo) achados.add(campo.toUpperCase());
  }
  return [...achados];
}

function semAcento(texto: string) {
  return texto.normalize("NFD").replace(/[\u0300-\u036f]/g, "");
}

/**
 * "Valor inválido para o campo Nível de Estoque": o RM diz o rótulo, não a coluna. Acha a coluna
 * entre `campos` pelo rótulo sem acento, espaço e "de/da/do" (Nível de Estoque -> NIVELESTOQUE).
 */
export function camposComValorInvalido(resposta: unknown, campos: string[]): string[] {
  const texto = typeof resposta === "string" ? resposta : JSON.stringify(resposta ?? "");
  const achados = new Set<string>();
  for (const m of texto.matchAll(/valor\s+inv[aá]lido\s+para\s+o\s+campo\s+([A-Za-zÀ-ÿ0-9_ ]+)/gi)) {
    const palavras = semAcento(m[1]).trim().split(/\s+/);
    // O rótulo pode vir seguido de outro texto ("Nível de Estoque O RM recusou..."): tenta do mais longo ao mais curto.
    for (let n = Math.min(palavras.length, 6); n >= 1; n--) {
      const alvo = palavras
        .slice(0, n)
        .filter((w) => !["de", "da", "do", "das", "dos", "e"].includes(w.toLowerCase()))
        .join("")
        .toUpperCase();
      const campo = alvo && campos.find((c) => c.toUpperCase() === alvo);
      if (campo) {
        achados.add(campo);
        break;
      }
    }
  }
  return [...achados];
}

/** Valores que um campo tem nos registros, do mais usado ao menos (para escolher um válido). */
export function valoresDoCampo(registros: Registro[], campo: string): { valor: string; total: number }[] {
  const conta = new Map<string, number>();
  for (const r of registros) {
    const v = r[campo];
    if (v === undefined || v === null || String(v).trim() === "" || typeof v === "object") continue;
    conta.set(String(v), (conta.get(String(v)) ?? 0) + 1);
  }
  return [...conta.entries()].map(([valor, total]) => ({ valor, total })).sort((a, b) => b.total - a.total);
}

/** Índices (entre `indices`) cujo registro repete a chave de um anterior. */
export function repetidosPelaChave(registros: Registro[], campoChave: string, indices: number[]): number[] {
  const vistos = new Set<string>();
  const repetidos: number[] = [];
  for (const i of indices) {
    const k = chaveDoRegistro(registros[i] ?? {}, campoChave);
    if (!k) continue;
    if (vistos.has(k)) repetidos.push(i);
    else vistos.add(k);
  }
  return repetidos;
}

/** Preenche `campo` só nos registros em que ele falta (ausente, null ou vazio). */
export function preencherOndeFalta(registros: Registro[], campo: string, texto: string, so?: Set<number>): Registro[] {
  return registros.map((r, i) => {
    if (so && !so.has(i)) return r;
    const atual = r[campo];
    return atual === undefined || atual === null || String(atual).trim() === "" ? definirCampo(r, campo, texto) : r;
  });
}

/** Todos os textos de uma resposta (em qualquer campo ou nível), um por linha. */
function textosDe(valor: unknown, saida: string[] = []): string[] {
  if (typeof valor === "string") saida.push(valor);
  else if (Array.isArray(valor)) valor.forEach((v) => textosDe(v, saida));
  else if (ehObjeto(valor)) Object.values(valor).forEach((v) => textosDe(v, saida));
  return saida;
}

/**
 * Violação de chave estrangeira: o SQL Server diz a restrição e a tabela ligada
 * ('...FOREIGN KEY constraint "FKTLOC_GFILIAL"... table "dbo.GFILIAL", column 'CODFILIAL'),
 * em inglês ou português. O RM às vezes repassa isso num campo da resposta.
 */
export function ligacaoQueFaltou(resposta: unknown): { restricao?: string; tabela?: string; coluna?: string } | null {
  const texto = textosDe(resposta).join("\n");
  const m =
    /FOREIGN\s+KEY(?:\s+constraint)?\s+"([^"]+)"[\s\S]*?(?:table|tabela)\s+"([^"]+)"(?:,\s*(?:column|coluna)\s+'([^']+)')?/i.exec(texto);
  if (m) return { restricao: m[1], tabela: m[2].replace(/^dbo\./i, ""), coluna: m[3] };
  const nome = /\b(FK[A-Z0-9_]+)\b/i.exec(texto);
  return nome ? { restricao: nome[1] } : null;
}

/** Texto curto do que o RM respondeu, com a explicação dos códigos conhecidos. */
export function mensagemDoRm(resposta: unknown): string {
  if (typeof resposta === "string") return resposta.slice(0, 400);
  if (!ehObjeto(resposta)) return "";
  const msgs = Array.isArray(resposta.messages) ? (resposta.messages as MensagemRm[]) : [];
  const partes = msgs
    .filter((m) => ehObjeto(m))
    .map((m) => {
      const texto = m.detail ?? m.message ?? "";
      // "O Campo SENHA é obrigatório!": o RM já disse o motivo -- a dica vai direto ao ponto.
      const nulo = REGEX_NULO.exec(texto);
      const faltou = /campo\s+(\w+)\s+é\s+obrigat/i.exec(texto)?.[1] ?? nulo?.[1] ?? nulo?.[2];
      const explicacao = faltou
        ? faltou.toUpperCase() === "SENHA"
          ? "Informe a \"Senha inicial para usuários novos\" em Opções de envio (ou preencha SENHA no JSON)."
          : `Esta base exige ${faltou} e o registro veio sem ele (ou null): preencha no JSON (no resultado do envio há um atalho para preencher em todos).`
        : /valor\s+inv[aá]lido\s+para\s+o\s+campo/i.test(texto)
          ? "Esta base não aceita o valor desse campo: veja o que ela usa num registro que já existe nela (no resultado do envio, \"Ver valores desta base\")."
          : m.code
          ? EXPLICACOES[m.code]
          : undefined;
      return [m.code ? `[${m.code}] ${texto}` : texto, explicacao].filter(Boolean).join(" ");
    })
    .filter(Boolean);
  const fk = ligacaoQueFaltou(resposta);
  const textoFk = fk
    ? `Ligação que falhou: ${fk.tabela ? `não existe o registro ligado em ${fk.tabela}${fk.coluna ? ` (campo ${fk.coluna})` : ""}` : ""}${fk.restricao ? `${fk.tabela ? ", " : ""}restrição ${fk.restricao}` : ""}.`
    : "";
  if (partes.length) return [textoFk, partes.join(" | ")].filter(Boolean).join(" ").slice(0, 1200);
  const direto = (resposta.message ?? resposta.Message ?? resposta.detail ?? resposta.mensagem) as string | undefined;
  return typeof direto === "string" ? direto.slice(0, 400) : "";
}

/** Rótulo curto do registro para listas (ex.: NOME ou DESCRICAO). */
export function descricaoDoRegistro(reg: Registro): string {
  for (const campo of ["NOME", "DESCRICAO", "NOMEFANTASIA", "TITULO"]) {
    const v = reg[campo];
    if (typeof v === "string" && v.trim()) return v;
  }
  return "";
}

// ---------------------------------------------------------------- ajustes do corpo antes do envio

/** Campos do primeiro nível, na ordem em que aparecem, com quantos registros têm cada um. */
export function camposDosRegistros(regs: Registro[]): { campo: string; total: number }[] {
  const contagem = new Map<string, number>();
  for (const r of regs) for (const k of Object.keys(r)) contagem.set(k, (contagem.get(k) ?? 0) + 1);
  return Array.from(contagem, ([campo, total]) => ({ campo, total }));
}

/** Tira os campos em todos os níveis (também nas tabelas filhas), como a limpeza do envio. */
export function removerCampos(reg: Registro, campos: string[]): Registro {
  const fora = new Set(campos);
  const limpar = (valor: unknown): unknown => {
    if (Array.isArray(valor)) return valor.map(limpar);
    if (!ehObjeto(valor)) return valor;
    const saida: Registro = {};
    for (const [k, v] of Object.entries(valor)) if (!fora.has(k)) saida[k] = limpar(v);
    return saida;
  };
  return limpar(reg) as Registro;
}

/**
 * Valor para gravar num campo, a partir do texto digitado: vazio vira null; se o campo já é
 * número no registro e o texto é numérico, continua número (código como "01" continua texto).
 */
export function valorDigitado(texto: string, atual: unknown): unknown {
  if (texto === "") return null;
  const numerico = /^-?\d+(\.\d+)?$/.test(texto.trim());
  return typeof atual === "number" && numerico ? Number(texto.trim()) : texto;
}

/** Mesmo valor num campo do primeiro nível (o campo é criado se faltar). */
export function definirCampo(reg: Registro, campo: string, texto: string): Registro {
  return { ...reg, [campo]: valorDigitado(texto, reg[campo]) };
}

export type ModoFiltro = "igual" | "contem" | "diferente" | "vazio" | "preenchido";

/** O registro atende ao filtro? Compara como texto, sem diferenciar maiúsculas nem espaços nas pontas. */
export function atendeFiltro(reg: Registro, campo: string, modo: ModoFiltro, valor: string): boolean {
  const bruto = reg[campo];
  const texto = bruto === null || bruto === undefined ? "" : typeof bruto === "object" ? JSON.stringify(bruto) : String(bruto);
  const a = texto.trim().toLowerCase();
  const b = valor.trim().toLowerCase();
  if (modo === "vazio") return a === "";
  if (modo === "preenchido") return a !== "";
  if (modo === "contem") return a.includes(b);
  if (modo === "diferente") return a !== b;
  return a === b;
}

function ordenado(valor: unknown): unknown {
  if (Array.isArray(valor)) return valor.map(ordenado);
  if (!ehObjeto(valor)) return valor;
  return Object.fromEntries(Object.keys(valor).sort().map((k) => [k, ordenado(valor[k])]));
}

/** Tira os registros repetidos (mesmo conteúdo, a ordem dos campos não importa); fica o primeiro. */
export function semRepetidos(regs: Registro[]): { registros: Registro[]; repetidos: number } {
  const vistos = new Set<string>();
  const registros = regs.filter((r) => {
    const k = JSON.stringify(ordenado(r));
    if (vistos.has(k)) return false;
    vistos.add(k);
    return true;
  });
  return { registros, repetidos: regs.length - registros.length };
}

/**
 * Divide a lista em partes para mandar ao site sem passar do limite do corpo (~4,5 MB na Vercel)
 * nem do limite de registros por chamada. Um registro maior que o limite vai sozinho.
 */
export function emPartes(regs: Registro[], maxCaracteres = 3_000_000, maxRegistros = 1000): Registro[][] {
  const partes: Registro[][] = [];
  let atual: Registro[] = [];
  let tamanho = 0;
  for (const r of regs) {
    const t = JSON.stringify(r).length + 1;
    if (atual.length && (tamanho + t > maxCaracteres || atual.length >= maxRegistros)) {
      partes.push(atual);
      atual = [];
      tamanho = 0;
    }
    atual.push(r);
    tamanho += t;
  }
  if (atual.length) partes.push(atual);
  return partes;
}

/**
 * O registro é da coligada? Registro sem CODCOLIGADA (cadastro global, ex.: usuário) passa em
 * qualquer filtro; coligada vazia = sem filtro.
 */
export function daColigada(reg: Registro, coligada: string): boolean {
  const c = coligada.trim();
  if (!c || !("CODCOLIGADA" in reg) || reg.CODCOLIGADA === null || reg.CODCOLIGADA === "") return true;
  return String(reg.CODCOLIGADA).trim() === c;
}

/**
 * Texto de um arquivo .json, qualquer que seja a codificação: UTF-8 (com ou sem BOM) ou UTF-16
 * (o que o PowerShell do Windows grava com ">" ou Out-File). Sem BOM e com cara de UTF-16
 * (bytes zero alternados), lê como UTF-16 também.
 */
export function decodificarJson(bytes: Uint8Array): string {
  const [a, b] = bytes;
  let codificacao = "utf-8";
  if (a === 0xff && b === 0xfe) codificacao = "utf-16le";
  else if (a === 0xfe && b === 0xff) codificacao = "utf-16be";
  else if (bytes.length >= 4 && bytes[1] === 0 && bytes[3] === 0 && a !== 0) codificacao = "utf-16le";
  else if (bytes.length >= 4 && a === 0 && bytes[2] === 0 && b !== 0) codificacao = "utf-16be";
  return new TextDecoder(codificacao).decode(bytes).replace(/^\uFEFF/, "");
}

export async function lerArquivoJson(arquivo: Blob): Promise<string> {
  return decodificarJson(new Uint8Array(await arquivo.arrayBuffer()));
}

/** Valor da chave só pelos campos (sem cair no "id"). "" se faltar algum campo. */
export function chaveDosCampos(reg: Registro, campoChave: string): string {
  const campos = camposDaChave(campoChave);
  if (!campos.length) return "";
  const valores = campos.map((c) => reg[c]);
  if (!valores.every((v) => v !== null && v !== undefined && String(v).trim() !== "")) return "";
  return valores.map((v) => String(v).trim()).join(SEPARADOR_CHAVE);
}

function pesoDoCampo(campo: string): number {
  const c = campo.toUpperCase();
  if (c === "CODCOLIGADA") return 0;
  if (c.startsWith("COD")) return 1;
  if (c.startsWith("ID")) return 2;
  if (c.startsWith("NUM")) return 3;
  return 4;
}

/**
 * Descobre o(s) campo(s) chave pelo "id" que o GET do RM devolve: "1$_$ICMS" com
 * CODCOLIGADA=1 e CODTRIBUTO="ICMS" -> "CODCOLIGADA,CODTRIBUTO". Vale para todos os
 * registros com id (cada parte do id tem de bater com o mesmo campo em todos).
 * "" quando não há id ou não dá para saber.
 */
export function descobrirCampoChave(registros: Registro[]): string {
  const comId = registros
    .filter((r) => typeof r.id === "string" || typeof r.id === "number")
    .slice(0, 500);
  if (!comId.length) return "";
  const tamanho = String(comId[0].id).split(SEPARADOR_CHAVE).length;
  let candidatos: string[][] | null = null;
  for (const r of comId) {
    const partes = String(r.id).split(SEPARADOR_CHAVE).map((p) => p.trim());
    if (partes.length !== tamanho || partes.some((p) => p === "")) return "";
    const porParte = partes.map((p) =>
      Object.entries(r)
        .filter(([k, v]) => k !== "id" && k !== "parent_id" && (typeof v === "string" || typeof v === "number"))
        .filter(([, v]) => String(v).trim() === p)
        .map(([k]) => k)
    );
    candidatos = candidatos === null ? porParte : candidatos.map((lista, i) => lista.filter((c) => porParte[i].includes(c)));
  }
  const escolhidos: string[] = [];
  for (const lista of candidatos ?? []) {
    const livres = lista.filter((c) => !escolhidos.includes(c));
    if (!livres.length) return "";
    escolhidos.push([...livres].sort((a, b) => pesoDoCampo(a) - pesoDoCampo(b))[0]);
  }
  return escolhidos.join(",");
}

/**
 * Quantos registros têm "id" do GET diferente da chave montada pelo campo chave
 * (sinal de campo chave errado: a consulta "já existe?" não acharia o registro).
 */
export function chaveNaoBateComId(registros: Registro[], campoChave: string): { total: number; exemplo?: { id: string; chave: string } } {
  if (!camposDaChave(campoChave).length) return { total: 0 };
  let total = 0;
  let exemplo: { id: string; chave: string } | undefined;
  for (const r of registros) {
    if (typeof r.id !== "string" && typeof r.id !== "number") continue;
    const id = String(r.id).trim();
    const chave = chaveDosCampos(r, campoChave);
    if (chave !== id) {
      total++;
      exemplo ??= { id, chave };
    }
  }
  return { total, exemplo };
}

const NUMERO_EM_TEXTO = /^-?\d+(\.\d+)?$/;

/**
 * Campos que vêm como número em uns registros e como número em texto em outros
 * (ex.: "NIVELESTOQUE": 1 e "NIVELESTOQUE": "1"): o RM pode não converter o texto e
 * tratar como null. Devolve o campo e quantos registros têm o valor em texto.
 */
export function camposComTipoMisto(registros: Registro[]): { campo: string; emTexto: number; emNumero: number }[] {
  const conta = new Map<string, { emTexto: number; emNumero: number }>();
  for (const r of registros) {
    for (const [k, v] of Object.entries(r)) {
      if (k === "id" || k === "parent_id") continue;
      const c = conta.get(k) ?? { emTexto: 0, emNumero: 0 };
      if (typeof v === "number") c.emNumero++;
      else if (typeof v === "string" && NUMERO_EM_TEXTO.test(v.trim())) c.emTexto++;
      else continue;
      conta.set(k, c);
    }
  }
  return [...conta.entries()]
    .filter(([, c]) => c.emTexto > 0 && c.emNumero > 0)
    .map(([campo, c]) => ({ campo, ...c }));
}

/** Troca o número em texto ("1") por número (1) no campo, em todos os registros. */
export function converterParaNumero(registros: Registro[], campo: string): Registro[] {
  return registros.map((r) => {
    const v = r[campo];
    return typeof v === "string" && NUMERO_EM_TEXTO.test(v.trim()) ? { ...r, [campo]: Number(v.trim()) } : r;
  });
}
