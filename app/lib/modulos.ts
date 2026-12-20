/**
 * Módulos do BackOffice: a navegação do site e o filtro das bibliotecas.
 * Espelha api/_lib/modulos.py (mesmas chaves). Para um módulo novo: acrescente aqui e lá.
 * Compras, Estoque e Faturamento são um módulo só ("materiais"), como no RM.
 */

export type ChaveModulo = "patrimonio" | "fiscal" | "financeiro" | "contabil" | "materiais";

/** Chaves de quando Compras, Estoque e Faturamento eram três módulos (links antigos). */
const ANTIGAS: Record<string, ChaveModulo> = { compras: "materiais", estoque: "materiais", faturamento: "materiais" };

export type Ferramenta = {
  href: string;
  titulo: string;
  descricao: string;
  etiquetas: string[];
  conector?: boolean; // usa o conector local (RM do cliente)
};

export type Modulo = {
  chave: ChaveModulo;
  nome: string;
  produto: string;
  descricao: string;
  icone: string; // path do SVG (24x24, traço)
  /** Ferramentas próprias do módulo (interpretador, validadores...). */
  ferramentas: Ferramenta[];
  /** O módulo tem XMLs de tipo de movimento (só Compras, Estoque e Faturamento). */
  xmls?: boolean;
};

const interpretador = (chave: ChaveModulo, produto: string, foco: string): Ferramenta => ({
  href: `/interpretador-mit041/${chave}`,
  titulo: `Interpretador MIT 041 — ${produto}`,
  descricao: `Envie a MIT 041 do módulo: ${foco}, com os pontos a confirmar e as parametrizações relacionadas.`,
  etiquetas: ["PDF", "MIT 041", "regras do módulo"],
});

const HUB_MIT41: Ferramenta = {
  href: "/hub-mit41",
  titulo: "Hub MIT 41 (tipos de movimento)",
  descricao: "Envie o PDF da MIT 041 de materiais: subprocessos (AS IS, TO BE, GAP) e o que está pronto, a ajustar ou a criar na biblioteca de XMLs.",
  etiquetas: ["PDF", "tipos de movimento"],
};

export const MODULOS: Modulo[] = [
  {
    chave: "patrimonio",
    nome: "Patrimônio",
    produto: "TOTVS Gestão Patrimonial",
    descricao: "Bens, grupos, depreciação, baixas, transferências e integração contábil.",
    icone: "M3 21h18M5 21V8l7-5 7 5v13M9 21v-6h6v6M9 11h.01M15 11h.01",
    ferramentas: [interpretador("patrimonio", "Gestão Patrimonial", "grupos patrimoniais, máscaras, cálculo e integrações")],
  },
  {
    chave: "fiscal",
    nome: "Fiscal",
    produto: "TOTVS Gestão Fiscal",
    descricao: "Tributos, escrituração, apuração, guias e obrigações acessórias.",
    icone: "M9 14l2 2 4-4M7 3h10a2 2 0 0 1 2 2v16l-3-2-2 2-2-2-2 2-2-2-3 2V5a2 2 0 0 1 2-2z",
    ferramentas: [interpretador("fiscal", "Gestão Fiscal", "estabelecimentos, tributos, apurações e obrigações")],
  },
  {
    chave: "financeiro",
    nome: "Financeiro",
    produto: "TOTVS Gestão Financeira",
    descricao: "Contas a pagar e a receber, baixas, bancos, CNAB e integração contábil.",
    icone: "M12 1v22M17 5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6",
    ferramentas: [
      interpretador("financeiro", "Gestão Financeira", "tipos de documento, naturezas, contas-caixa e integrações"),
      {
        href: "/validador-cnab",
        titulo: "Validador de CNAB",
        descricao: "Valide CNAB 240, 400 e registro online (BB e Caixa), com linha, posição e como corrigir.",
        etiquetas: ["CNAB 240/400"],
      },
    ],
  },
  {
    chave: "contabil",
    nome: "Contábil",
    produto: "TOTVS Gestão Contábil",
    descricao: "Plano de contas, centro de custo, lançamentos, eventos e rotinas legais.",
    icone: "M4 4h16v16H4zM4 9h16M9 9v11",
    ferramentas: [
      interpretador("contabil", "Gestão Contábil", "plano de contas, máscaras, períodos e eventos contábeis"),
      {
        href: "/evento-contabil-automatico",
        titulo: "Evento Contábil Automático",
        descricao: "Postman facilitado: puxe eventos contábeis de uma base, junte arquivos JSON e envie para outra.",
        etiquetas: ["JSON", "entre bases"],
        conector: true,
      },
    ],
  },
  {
    chave: "materiais",
    nome: "Compras, Estoque e Faturamento",
    produto: "TOTVS Gestão de Estoque, Compras e Faturamento",
    descricao: "Solicitações, cotações, pedidos, notas de entrada e saída, produtos, locais de estoque, requisições, transferências e NFS-e.",
    icone: "M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16zM3.3 7L12 12l8.7-5M12 22V12",
    ferramentas: [HUB_MIT41],
    xmls: true,
  },
];

export const POR_CHAVE = Object.fromEntries(MODULOS.map((m) => [m.chave, m])) as Record<ChaveModulo, Modulo>;

export function ehModulo(chave: string | null | undefined): chave is ChaveModulo {
  return !!chave && chave in POR_CHAVE;
}

export function nomeDoModulo(chave: string): string {
  const c = paraChaveAtual(chave);
  return c ? POR_CHAVE[c].nome : chave;
}

/** Chave atual de um módulo (aceita as antigas compras/estoque/faturamento); "" se não existir. */
export function paraChaveAtual(chave: string | null | undefined): ChaveModulo | "" {
  const c = (chave ?? "").trim().toLowerCase();
  if (ehModulo(c)) return c;
  return ANTIGAS[c] ?? "";
}

/**
 * Nome da biblioteca de XMLs de parâmetros: "Parâmetros Gerais" só em Compras, Estoque e
 * Faturamento (é o nome da tela no RM); nos demais módulos e na visão geral, "XML de parâmetros".
 */
export function nomeBibliotecaParametros(chave?: string | null): string {
  return paraChaveAtual(chave) === "materiais" ? "Parâmetros Gerais" : "XML de parâmetros";
}

export type ChaveCadastroJson = "series" | "tipos-documento" | "tributos" | "locais-estoque" | "grupos-patrimonio";
export type ContagemBiblioteca = "parametros" | "formulas" | "xmls" | ChaveCadastroJson;

/**
 * Bibliotecas de cadastros em JSON (REST DataServer do RM), uma por tipo de
 * api/_lib/cadastros_json.py (mesmas chaves): GET de uma base, classificação e POST em massa em outra.
 */
export const CADASTROS_JSON: {
  contagem: ChaveCadastroJson;
  modulo: ChaveModulo;
  href: string;
  titulo: string;
  descricao: string;
}[] = [
  {
    contagem: "series",
    modulo: "materiais",
    href: "/cadastro-series",
    titulo: "Séries",
    descricao: "Cadastros de série (TSERIE) em JSON, classificados: suba os seus e envie vários de uma vez para outra base.",
  },
  {
    contagem: "locais-estoque",
    modulo: "materiais",
    href: "/cadastro-locais-estoque",
    titulo: "Locais de estoque",
    descricao: "Locais de estoque (EstLOCData) em JSON, por filial: puxe de uma base, classifique e envie vários de uma vez para outra.",
  },
  {
    contagem: "tipos-documento",
    modulo: "financeiro",
    href: "/cadastro-tipos-documento",
    titulo: "Tipos de documento",
    descricao: "Tipos de documento (FTDO) em JSON, classificados: suba os seus e envie vários de uma vez para outra base.",
  },
  {
    contagem: "tributos",
    modulo: "fiscal",
    href: "/cadastro-tributos",
    titulo: "Tributos",
    descricao: "Cadastro de tributos (FisTributoData) em JSON: puxe de uma base, classifique e envie vários de uma vez para outra.",
  },
  {
    contagem: "grupos-patrimonio",
    modulo: "patrimonio",
    href: "/cadastro-grupos-patrimonio",
    titulo: "Grupos de patrimônio",
    descricao: "Grupos patrimoniais (PatGrupoPatrimonioData) em JSON: puxe de uma base, classifique e envie vários de uma vez para outra.",
  },
];

/** Bibliotecas do módulo: as comuns (filtradas pelo módulo na própria página) e as próprias dele. */
export function bibliotecasDoModulo(m: Modulo): (Ferramenta & { contagem: ContagemBiblioteca })[] {
  const lista: (Ferramenta & { contagem: ContagemBiblioteca })[] = [
    {
      href: `/parametros-gerais?modulo=${m.chave}`,
      titulo: nomeBibliotecaParametros(m.chave),
      descricao: `XMLs de parâmetros do ${m.produto.replace("TOTVS ", "")}, por categoria: veja os valores de cada tela, suba os seus e baixe.`,
      etiquetas: ["XML do RM", "biblioteca"],
      contagem: "parametros",
    },
    {
      href: `/cadastro-formulas?modulo=${m.chave}`,
      titulo: "Fórmulas TOTVS",
      descricao: "Fórmulas exportadas do RM: encontre pelo código, título ou descrição, leia o texto e baixe uma ou várias.",
      etiquetas: [".TotvsFormula", "biblioteca"],
      contagem: "formulas",
    },
  ];
  if (m.xmls)
    lista.push({
      href: `/buscador-xml?modulo=${m.chave}`,
      titulo: "Dicionário de XMLs (tipos de movimento)",
      descricao: "Templates de tipos de movimento do módulo, com a regra de negócio e a finalidade de cada um; baixe higienizado.",
      etiquetas: ["biblioteca de XMLs"],
      contagem: "xmls",
    });
  for (const c of CADASTROS_JSON.filter((x) => x.modulo === m.chave))
    lista.push({
      href: c.href,
      titulo: c.titulo,
      descricao: c.descricao,
      etiquetas: ["JSON", "biblioteca", "envio em massa"],
      contagem: c.contagem,
      conector: true,
    });
  return lista;
}

/** Ferramentas que não pertencem a um módulo só. */
export const FERRAMENTAS_GERAIS: Ferramenta[] = [
  {
    href: "/gerador-dataserver",
    titulo: "Cadastro de usuários (GUSUARIO)",
    descricao: "Planilha para o cliente, validação em lote e envio dos usuários ao RM com um clique.",
    etiquetas: ["GlbUsuarioData", "planilha"],
    conector: true,
  },
  {
    href: "/parametros-gerais",
    titulo: "XML de parâmetros (todos os módulos)",
    descricao: "A biblioteca completa de XMLs de parâmetros, com filtro por módulo e categoria.",
    etiquetas: ["biblioteca"],
  },
  {
    href: "/cadastro-formulas",
    titulo: "Fórmulas TOTVS (todos os módulos)",
    descricao: "Todas as fórmulas guardadas, com filtro por módulo e sistema.",
    etiquetas: ["biblioteca"],
  },
  {
    href: "/buscador-xml",
    titulo: "Dicionário de XMLs (todos os grupos)",
    descricao: "Todos os templates de tipos de movimento, por grupo.",
    etiquetas: ["biblioteca"],
  },
];

/** Lê ?modulo= da URL (no navegador) e mantém a URL em dia quando o filtro muda. */
export function moduloDaUrl(): ChaveModulo | "" {
  if (typeof window === "undefined") return "";
  return paraChaveAtual(new URLSearchParams(window.location.search).get("modulo"));
}

export function gravarModuloNaUrl(modulo: string) {
  const url = new URL(window.location.href);
  if (modulo) url.searchParams.set("modulo", modulo);
  else url.searchParams.delete("modulo");
  window.history.replaceState(null, "", url.toString());
}
