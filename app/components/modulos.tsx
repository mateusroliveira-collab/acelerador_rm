"use client";

import Link from "next/link";
import { MODULOS, type Ferramenta } from "../lib/modulos";

/** Ícone de traço 24x24 a partir de um path. */
export function Icone({ d, tamanho = 22 }: { d: string; tamanho?: number }) {
  return (
    <svg width={tamanho} height={tamanho} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
      <path d={d} />
    </svg>
  );
}

/** Chips de módulo (com contagem) para filtrar as bibliotecas. "" = todos. */
export function FiltroModulos({
  valor,
  contagens,
  onChange,
  somente,
}: {
  valor: string;
  contagens?: Record<string, number>;
  onChange: (modulo: string) => void;
  /** Mostra só estes módulos (ex.: os que têm XMLs de movimento). */
  somente?: string[];
}) {
  const lista = MODULOS.filter((m) => !somente || somente.includes(m.chave));
  const chip = (ativo: boolean) =>
    `inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-medium transition ${
      ativo ? "border-brand bg-brand text-white" : "border-line bg-surface text-ink hover:border-brand"
    }`;
  return (
    <div className="flex flex-wrap gap-1.5" role="group" aria-label="Filtrar por módulo">
      <button type="button" onClick={() => onChange("")} aria-pressed={!valor} className={chip(!valor)}>
        Todos os módulos
      </button>
      {lista.map((m) => (
        <button key={m.chave} type="button" onClick={() => onChange(m.chave)} aria-pressed={valor === m.chave} className={chip(valor === m.chave)}>
          <Icone d={m.icone} tamanho={13} />
          {m.nome}
          {contagens && <span className={valor === m.chave ? "text-white/80" : "text-muted"}>{contagens[m.chave] ?? 0}</span>}
        </button>
      ))}
    </div>
  );
}

/** Cartão de ferramenta (página inicial e páginas de módulo). */
export function CartaoFerramenta({ f, icone, extra }: { f: Ferramenta; icone: string; extra?: string }) {
  return (
    <Link
      href={f.href}
      className="group flex gap-4 rounded-xl border border-line bg-surface p-5 shadow-sm transition hover:-translate-y-0.5 hover:border-brand hover:shadow-md"
    >
      <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-brand/10 text-brand-light transition group-hover:bg-brand group-hover:text-white">
        <Icone d={icone} />
      </span>
      <span className="min-w-0">
        <span className="flex items-center gap-2">
          <span className="font-display text-lg font-bold text-ink">{f.titulo}</span>
          <span className="text-muted transition group-hover:translate-x-0.5 group-hover:text-ink">→</span>
        </span>
        <span className="mt-1 block text-sm leading-relaxed text-muted">{f.descricao}</span>
        <span className="mt-3 flex flex-wrap gap-1.5">
          {extra && <span className="rounded-full bg-brand/15 px-2 py-0.5 text-[11px] font-medium text-brand-light">{extra}</span>}
          {f.conector && <span className="rounded-full bg-action/15 px-2 py-0.5 text-[11px] font-medium text-action">usa o conector</span>}
          {f.etiquetas.map((t) => (
            <span key={t} className="rounded-full border border-line px-2 py-0.5 text-[11px] text-muted">
              {t}
            </span>
          ))}
        </span>
      </span>
    </Link>
  );
}
