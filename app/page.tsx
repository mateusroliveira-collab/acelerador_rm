import Link from "next/link";
import type { ReactNode } from "react";
import { Header } from "./components/Header";

type Ferramenta = {
  href: string;
  titulo: string;
  descricao: string;
  icone: ReactNode;
  etiquetas: string[];
  conector?: boolean; // usa o conector local (RM do cliente)
};

const i = (d: string) => (
  <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
    <path d={d} />
  </svg>
);

const grupos: { titulo: string; descricao: string; ferramentas: Ferramenta[] }[] = [
  {
    titulo: "Parametrização de movimentos",
    descricao: "Da MIT 41 ao XML do tipo de movimento.",
    ferramentas: [
      {
        href: "/hub-mit41",
        titulo: "Hub MIT 41",
        descricao: "Envie o PDF da MIT 041: subprocessos (AS IS, TO BE, GAP) e o que está pronto, a ajustar ou a criar na biblioteca de XMLs.",
        icone: i("M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8zM14 2v6h6M9 13h6M9 17h6"),
        etiquetas: ["PDF", "análise por regras"],
      },
      {
        href: "/buscador-xml",
        titulo: "Buscador de XML",
        descricao: "Encontre templates de tipos de movimento, veja a regra de negócio de cada um e baixe higienizado.",
        icone: i("M11 19a8 8 0 1 0 0-16 8 8 0 0 0 0 16zM21 21l-4.35-4.35"),
        etiquetas: ["biblioteca de XMLs"],
      },
    ],
  },
  {
    titulo: "Parâmetros e fórmulas",
    descricao: "Bibliotecas prontas para importar no RM.",
    ferramentas: [
      {
        href: "/parametros-gerais",
        titulo: "Parâmetros Gerais",
        descricao: "Arquivos de parâmetros gerais exportados do RM: veja cada página com os valores, suba os seus e baixe um ou vários.",
        icone: i("M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"),
        etiquetas: ["XML do RM", "biblioteca"],
      },
      {
        href: "/cadastro-formulas",
        titulo: "Cadastro de Fórmulas",
        descricao: "Suba fórmulas exportadas do RM, encontre pelo código e título, leia o texto e baixe uma ou várias num arquivo só.",
        icone: i("M4 4h16v16H4zM8 9h3M9.5 7.5v3M13 9h3M8 15.5l3-3M8 12.5l3 3M13 14h3M13 16h3"),
        etiquetas: [".TotvsFormula", "biblioteca"],
      },
    ],
  },
  {
    titulo: "Integração com o RM",
    descricao: "Leem e gravam no RM do cliente pelo conector, na sua máquina.",
    ferramentas: [
      {
        href: "/gerador-dataserver",
        titulo: "Cadastro da GUSUARIO",
        descricao: "Planilha para o cliente, validação em lote e envio dos usuários ao RM com um clique.",
        icone: i("M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM19 8v6M22 11h-6"),
        etiquetas: ["GlbUsuarioData", "planilha"],
        conector: true,
      },
      {
        href: "/evento-contabil-automatico",
        titulo: "Evento Contábil Automático",
        descricao: "Postman facilitado: puxe eventos contábeis de uma base, junte arquivos JSON e envie para outra.",
        icone: i("M3 12h4l3-8 4 16 3-8h4"),
        etiquetas: ["JSON", "entre bases"],
        conector: true,
      },
    ],
  },
  {
    titulo: "Financeiro",
    descricao: "Arquivos bancários.",
    ferramentas: [
      {
        href: "/validador-cnab",
        titulo: "Validador de CNAB",
        descricao: "Valide CNAB 240, 400 e registro online (BB e Caixa), com linha, posição e como corrigir.",
        icone: i("M2 7h20v12H2zM2 11h20M6 15h4"),
        etiquetas: ["CNAB 240/400"],
      },
    ],
  },
];

export default function HomePage() {
  return (
    <main className="min-h-screen px-5 py-8 md:px-10 lg:px-16">
      <div className="mx-auto max-w-5xl">
        <Header />

        <section className="mt-12">
          <p className="font-mono text-xs uppercase tracking-[0.2em] text-action">Agentes aceleradores</p>
          <h1 className="mt-3 max-w-3xl font-display text-4xl font-bold leading-tight tracking-tight text-ink md:text-5xl">
            Aceleradores de implantação SPUB com IA
          </h1>
          <p className="mt-4 max-w-2xl text-muted">
            Ferramentas para o dia a dia da implantação do TOTVS RM: ler a MIT, achar e limpar XMLs, validar arquivos
            de banco e carregar cadastros no RM do cliente.
          </p>
        </section>

        <div className="mt-6 flex flex-wrap items-center gap-3 rounded-xl border border-brand/40 bg-brand/5 px-4 py-3 text-sm">
          <span className="flex h-8 w-8 items-center justify-center rounded-full bg-brand text-white">
            {i("M8 12h8M12 8v8M3 12a9 9 0 1 0 18 0 9 9 0 0 0-18 0z")}
          </span>
          <p className="min-w-[14rem] flex-1 text-ink">
            <strong>Vai falar com o RM?</strong>{" "}
            <span className="text-muted">
              Baixe o conector, dê dois cliques e use o Acelerador por <code>http://127.0.0.1:8765</code>: já abre
              conectado.
            </span>
          </p>
          <a
            href="/conector/conector_rm.py"
            download
            className="rounded-lg bg-action px-4 py-2 text-sm font-semibold text-white shadow-sm transition hover:bg-action-hover"
          >
            Baixar conector
          </a>
        </div>

        {grupos.map((g) => (
          <section key={g.titulo} className="mt-10">
            <div className="flex items-baseline gap-3">
              <h2 className="font-display text-lg font-bold text-ink">{g.titulo}</h2>
              <p className="text-sm text-muted">{g.descricao}</p>
            </div>
            <div className="mt-4 grid gap-4 sm:grid-cols-2">
              {g.ferramentas.map((f) => (
                <Link
                  key={f.href}
                  href={f.href}
                  className="group flex gap-4 rounded-xl border border-line bg-surface p-5 shadow-sm transition hover:-translate-y-0.5 hover:border-brand hover:shadow-md"
                >
                  <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-brand/10 text-brand-light transition group-hover:bg-brand group-hover:text-white">
                    {f.icone}
                  </span>
                  <span className="min-w-0">
                    <span className="flex items-center gap-2">
                      <span className="font-display text-lg font-bold text-ink">{f.titulo}</span>
                      <span className="text-muted transition group-hover:translate-x-0.5 group-hover:text-ink">→</span>
                    </span>
                    <span className="mt-1 block text-sm leading-relaxed text-muted">{f.descricao}</span>
                    <span className="mt-3 flex flex-wrap gap-1.5">
                      {f.conector && (
                        <span className="rounded-full bg-action/15 px-2 py-0.5 text-[11px] font-medium text-action">
                          usa o conector
                        </span>
                      )}
                      {f.etiquetas.map((t) => (
                        <span key={t} className="rounded-full border border-line px-2 py-0.5 text-[11px] text-muted">
                          {t}
                        </span>
                      ))}
                    </span>
                  </span>
                </Link>
              ))}
            </div>
          </section>
        ))}

        <footer className="mt-24 mb-12 rounded-2xl border border-line bg-surface/50 px-6 py-6 shadow-sm md:px-8">
          <div className="flex flex-col gap-6 md:flex-row md:items-center md:justify-between">
            
            {/* Time Técnico */}
            <div className="flex-1">
              <h3 className="flex items-center gap-2 text-[10px] font-bold uppercase tracking-widest text-muted">
                <svg className="h-3.5 w-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                  <path strokeLinecap="round" strokeLinejoin="round" d="M10 20l4-16m4 4l4 4-4 4M6 16l-4-4 4-4" />
                </svg>
                Time Técnico
              </h3>
              {/* Usando grid com 4 colunas para distribuir o espaçamento por igual */}
              <div className="mt-4 grid grid-cols-2 gap-4 sm:grid-cols-4">
                {[
                  { nome: "Adonias Ferreira", inicial: "A" },
                  { nome: "Mateus Rodrigues", inicial: "M" },
                  { nome: "Moises Alexandre", inicial: "M" },
                  { nome: "Wanderson Bento ", inicial: "W" },
                ].map((membro) => (
                  <div key={membro.nome} className="flex items-center gap-2.5 transition hover:opacity-80">
                    <div className="flex h-7 w-7 items-center justify-center rounded-full bg-brand/10 text-xs font-bold text-brand-light">
                      {membro.inicial}
                    </div>
                    <span className="text-sm font-medium text-ink">{membro.nome}</span>
                  </div>
                ))}
              </div>
            </div>

            {/* Divisor mobile */}
            <div className="h-px w-full bg-line md:hidden"></div>

            {/* Coordenação */}
            <div className="md:border-l md:border-line md:pl-8">
              <h3 className="flex items-center gap-2 text-[10px] font-bold uppercase tracking-widest text-muted">
                <svg className="h-3.5 w-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                  <path strokeLinecap="round" strokeLinejoin="round" d="M9 12l2 2 4-4m5.618-4.016A11.955 11.955 0 0112 2.944a11.955 11.955 0 01-8.618 3.04A12.02 12.02 0 003 9c0 5.591 3.824 10.29 9 11.622 5.176-1.332 9-6.03 9-11.622 0-1.042-.133-2.052-.382-3.016z" />
                </svg>
                Coordenação
              </h3>
              <div className="mt-4 flex items-center gap-2.5">
                <div className="flex h-7 w-7 items-center justify-center rounded-full bg-action/10 text-xs font-bold text-action">
                  R
                </div>
                <span className="text-sm font-medium text-ink">Rodrigo Silveira do Amaral</span>
              </div>
            </div>

          </div>
        </footer>

      </div>
    </main>
  );
}