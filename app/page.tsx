import Link from "next/link";
import { Header } from "./components/Header";
import { CartaoFerramenta, Icone } from "./components/modulos";
import { FERRAMENTAS_GERAIS, MODULOS } from "./lib/modulos";

const i = (d: string) => (
  <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
    <path d={d} />
  </svg>
);

const ICONE_GERAL: Record<string, string> = {
  "/gerador-dataserver": "M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM19 8v6M22 11h-6",
  "/parametros-gerais": "M4 21v-7M4 10V3M12 21v-9M12 8V3M20 21v-5M20 12V3M1 14h6M9 8h6M17 16h6",
  "/cadastro-formulas": "M4 4h16v16H4zM8 9h3M9.5 7.5v3M13 9h3M8 15.5l3-3M8 12.5l3 3M13 14h3M13 16h3",
  "/buscador-xml": "M11 19a8 8 0 1 0 0-16 8 8 0 0 0 0 16zM21 21l-4.35-4.35",
};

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
            Ferramentas para o dia a dia da implantação do BackOffice TOTVS RM, organizadas por módulo: interpretar a
            MIT 041, reaproveitar parâmetros, fórmulas e XMLs, validar arquivos de banco e carregar cadastros no RM do cliente.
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

        <section className="mt-10">
          <div className="flex items-baseline gap-3">
            <h2 className="font-display text-lg font-bold text-ink">Módulos do BackOffice</h2>
            <p className="text-sm text-muted">Cada módulo com o seu interpretador da MIT 041 e as suas bibliotecas.</p>
          </div>
          <div className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {MODULOS.map((m) => (
              <Link
                key={m.chave}
                href={`/modulos/${m.chave}`}
                className="group flex flex-col gap-3 rounded-xl border border-line bg-surface p-5 shadow-sm transition hover:-translate-y-0.5 hover:border-brand hover:shadow-md"
              >
                <span className="flex items-center gap-3">
                  <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-brand/10 text-brand-light transition group-hover:bg-brand group-hover:text-white">
                    <Icone d={m.icone} />
                  </span>
                  <span className="min-w-0">
                    <span className="flex items-center gap-2">
                      <span className="font-display text-lg font-bold text-ink">{m.nome}</span>
                      <span className="text-muted transition group-hover:translate-x-0.5 group-hover:text-ink">→</span>
                    </span>
                    <span className="block truncate text-[11px] text-muted">{m.produto}</span>
                  </span>
                </span>
                <span className="text-sm leading-relaxed text-muted">{m.descricao}</span>
              </Link>
            ))}
          </div>
        </section>

        <section className="mt-10">
          <div className="flex items-baseline gap-3">
            <h2 className="font-display text-lg font-bold text-ink">Para todos os módulos</h2>
            <p className="text-sm text-muted">Cadastros globais e as bibliotecas completas.</p>
          </div>
          <div className="mt-4 grid gap-4 sm:grid-cols-2">
            {FERRAMENTAS_GERAIS.map((f) => (
              <CartaoFerramenta key={f.href} f={f} icone={ICONE_GERAL[f.href] ?? ICONE_GERAL["/buscador-xml"]} />
            ))}
          </div>
        </section>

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