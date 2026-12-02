"use client";

import Link from "next/link";
import type { ReactNode } from "react";
import { Header } from "./Header";

/**
 * Peças visuais compartilhadas: o mesmo jeito de página, seção, aviso e botão
 * em todas as ferramentas.
 */

// --- Classes reutilizáveis ----------------------------------------------------

export const estilo = {
  campo:
    "w-full rounded-lg border border-line bg-paper px-3 py-2 text-sm text-ink placeholder:text-muted/70 transition focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand/20 disabled:opacity-60",
  rotulo: "text-xs font-medium text-muted",
  botao:
    "inline-flex items-center justify-center gap-2 rounded-lg bg-action px-4 py-2 text-sm font-semibold text-white shadow-sm transition hover:bg-action-hover disabled:cursor-not-allowed disabled:opacity-50",
  botaoSecundario:
    "inline-flex items-center justify-center gap-1.5 rounded-lg border border-line bg-surface px-3 py-1.5 text-xs font-medium text-ink transition hover:border-brand hover:text-brand-light disabled:cursor-not-allowed disabled:opacity-50",
  botaoPerigo:
    "inline-flex items-center justify-center gap-2 rounded-lg bg-red-600 px-4 py-2 text-sm font-semibold text-white shadow-sm transition hover:bg-red-700 disabled:cursor-not-allowed disabled:opacity-50",
};

// --- Página de ferramenta -----------------------------------------------------

export function PaginaFerramenta({
  titulo,
  descricao,
  selo,
  largura = "5xl",
  voltar = true,
  children,
}: {
  titulo: string;
  descricao?: ReactNode;
  selo?: string;
  largura?: "3xl" | "4xl" | "5xl" | "6xl";
  /** Mostra "← Ferramentas" (a página pública do cliente não mostra). */
  voltar?: boolean;
  children: ReactNode;
}) {
  const max = { "3xl": "max-w-3xl", "4xl": "max-w-4xl", "5xl": "max-w-5xl", "6xl": "max-w-6xl" }[largura];
  return (
    <main className="min-h-screen px-5 py-8 md:px-10 lg:px-16">
      <div className={`mx-auto ${max}`}>
        <Header />
        {voltar && (
        <nav className="mt-8 text-xs text-muted" aria-label="Caminho">
          <Link href="/" className="inline-flex items-center gap-1 transition hover:text-ink">
            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5">
              <path d="M15 18l-6-6 6-6" />
            </svg>
            Ferramentas
          </Link>
        </nav>
        )}
        <header className={voltar ? "mt-3" : "mt-10"}>
          <div className="flex flex-wrap items-center gap-3">
            <h1 className="font-display text-3xl font-bold tracking-tight text-ink md:text-4xl">{titulo}</h1>
            {selo && (
              <span className="rounded-full border border-brand/40 bg-brand/10 px-2.5 py-0.5 text-[11px] font-medium text-brand-light">
                {selo}
              </span>
            )}
          </div>
          {descricao && <div className="mt-2 max-w-3xl text-sm leading-relaxed text-muted">{descricao}</div>}
        </header>
        <div className="mt-8">{children}</div>
      </div>
    </main>
  );
}

// --- Seção (cartão) -------------------------------------------------------------

export function Secao({
  numero,
  titulo,
  descricao,
  direita,
  destaque = false,
  children,
  className = "",
}: {
  numero?: number;
  titulo?: ReactNode;
  descricao?: ReactNode;
  direita?: ReactNode;
  destaque?: boolean;
  children?: ReactNode;
  className?: string;
}) {
  return (
    <section
      className={`rounded-xl border bg-surface p-5 shadow-sm ${destaque ? "border-brand/50" : "border-line"} ${className}`}
    >
      {(titulo || direita) && (
        <div className="mb-4 flex flex-wrap items-start gap-3">
          {numero !== undefined && (
            <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-brand text-xs font-bold text-white">
              {numero}
            </span>
          )}
          <div className="min-w-0 flex-1">
            {titulo && <h2 className="font-display text-base font-bold leading-7 text-ink">{titulo}</h2>}
            {descricao && <p className="mt-0.5 text-xs leading-relaxed text-muted">{descricao}</p>}
          </div>
          {direita}
        </div>
      )}
      {children}
    </section>
  );
}

// --- Aviso ----------------------------------------------------------------------

const CORES_AVISO = {
  info: "border-brand/30 bg-brand/5 text-ink",
  sucesso: "border-emerald-300 bg-emerald-50 text-emerald-900 dark:border-emerald-500/30 dark:bg-emerald-500/10 dark:text-emerald-200",
  atencao: "border-amber-300 bg-amber-50 text-amber-900 dark:border-amber-500/30 dark:bg-amber-500/10 dark:text-amber-200",
  erro: "border-red-300 bg-red-50 text-red-800 dark:border-red-500/30 dark:bg-red-500/10 dark:text-red-200",
};

export function Aviso({
  tipo = "info",
  children,
  className = "",
}: {
  tipo?: keyof typeof CORES_AVISO;
  children: ReactNode;
  className?: string;
}) {
  return (
    <div role={tipo === "erro" ? "alert" : undefined} className={`rounded-lg border px-3 py-2 text-xs leading-relaxed ${CORES_AVISO[tipo]} ${className}`}>
      {children}
    </div>
  );
}

// --- Selo de estado ---------------------------------------------------------------

export function Selo({ tipo, children }: { tipo: "ok" | "erro" | "neutro" | "atencao"; children: ReactNode }) {
  const cores = {
    ok: "bg-emerald-100 text-emerald-800 dark:bg-emerald-500/15 dark:text-emerald-300",
    erro: "bg-red-100 text-red-800 dark:bg-red-500/15 dark:text-red-300",
    atencao: "bg-amber-100 text-amber-800 dark:bg-amber-500/15 dark:text-amber-300",
    neutro: "bg-paper text-muted border border-line",
  }[tipo];
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-[11px] font-medium ${cores}`}>
      {children}
    </span>
  );
}

// --- Barra de progresso ------------------------------------------------------------

export function BarraProgresso({ feitos, total, rotulo }: { feitos: number; total: number; rotulo?: string }) {
  const pct = total > 0 ? Math.min(100, Math.round((feitos / total) * 100)) : 0;
  return (
    <div>
      <div className="flex justify-between text-xs text-muted">
        <span>{rotulo}</span>
        <span className="font-mono">
          {feitos}/{total} · {pct}%
        </span>
      </div>
      <div className="mt-1 h-2 overflow-hidden rounded-full bg-line" role="progressbar" aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100}>
        <div className="h-full rounded-full bg-action transition-all duration-300" style={{ width: `${pct}%` }} />
      </div>
    </div>
  );
}
