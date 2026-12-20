"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { CartaoFerramenta, Icone } from "../../components/modulos";
import { PaginaFerramenta } from "../../components/ui";
import { MODULOS, POR_CHAVE, bibliotecasDoModulo, type ChaveModulo, type ContagemBiblioteca } from "../../lib/modulos";

type Contagens = Partial<Record<ContagemBiblioteca, number>>;

const ICONE_BIBLIOTECA = {
  parametros: "M4 21v-7M4 10V3M12 21v-9M12 8V3M20 21v-5M20 12V3M1 14h6M9 8h6M17 16h6",
  formulas: "M4 4h16v16H4zM8 9h3M9.5 7.5v3M13 9h3M8 15.5l3-3M8 12.5l3 3M13 14h3M13 16h3",
  xmls: "M11 19a8 8 0 1 0 0-16 8 8 0 0 0 0 16zM21 21l-4.35-4.35",
  series: "M4 6h16M4 12h16M4 18h10M18 16v4M16 18h4",
  "tipos-documento": "M14 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9zM14 3v6h6M8 13h8M8 17h5",
  tributos: "M19 5L5 19M6.5 9a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5zM17.5 20a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5z",
  "locais-estoque": "M3 21V8l9-5 9 5v13M7 21v-8h10v8M7 17h10",
  "grupos-patrimonio": "M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z",
} satisfies Record<ContagemBiblioteca, string>;

export function PaginaModulo({ chave }: { chave: ChaveModulo }) {
  const m = POR_CHAVE[chave];
  const [contagens, setContagens] = useState<Contagens | null>(null);

  useEffect(() => {
    let vivo = true;
    fetch("/api/modulos")
      .then((r) => (r.ok ? r.json() : null))
      .then((lista: { chave: string; bibliotecas: Contagens }[] | null) => {
        const meu = lista?.find((x) => x.chave === chave);
        if (vivo && meu) setContagens(meu.bibliotecas);
      })
      .catch(() => undefined);
    return () => {
      vivo = false;
    };
  }, [chave]);

  const plural = (n: number, um: string, varios: string) => `${n} ${n === 1 ? um : varios}`;
  const rotulo = {
    parametros: ["arquivo", "arquivos"],
    formulas: ["fórmula", "fórmulas"],
    xmls: ["XML", "XMLs"],
    series: ["série", "séries"],
    "tipos-documento": ["tipo", "tipos"],
    tributos: ["tributo", "tributos"],
    "locais-estoque": ["local", "locais"],
    "grupos-patrimonio": ["grupo", "grupos"],
  } as const;

  return (
    <PaginaFerramenta titulo={m.nome} selo={m.produto} descricao={m.descricao}>
      <div className="space-y-10">
        <section>
          <h2 className="font-display text-lg font-bold text-ink">Ferramentas do módulo</h2>
          <div className="mt-4 grid gap-4 sm:grid-cols-2">
            {m.ferramentas.map((f) => (
              <CartaoFerramenta key={f.href} f={f} icone={m.icone} />
            ))}
          </div>
        </section>

        <section>
          <div className="flex items-baseline gap-3">
            <h2 className="font-display text-lg font-bold text-ink">Bibliotecas</h2>
            <p className="text-sm text-muted">Já filtradas para {m.nome}.</p>
          </div>
          <div className="mt-4 grid gap-4 sm:grid-cols-2">
            {bibliotecasDoModulo(m).map((f) => {
              const n = contagens?.[f.contagem];
              const [um, varios] = rotulo[f.contagem];
              return (
                <CartaoFerramenta
                  key={f.href}
                  f={f}
                  icone={ICONE_BIBLIOTECA[f.contagem]}
                  extra={n === undefined ? undefined : plural(n, um, varios)}
                />
              );
            })}
          </div>
        </section>

        <nav aria-label="Outros módulos" className="flex flex-wrap gap-1.5 border-t border-line pt-6">
          {MODULOS.filter((x) => x.chave !== chave).map((x) => (
            <Link
              key={x.chave}
              href={`/modulos/${x.chave}`}
              className="inline-flex items-center gap-1.5 rounded-full border border-line bg-surface px-3 py-1 text-xs text-ink transition hover:border-brand"
            >
              <Icone d={x.icone} tamanho={13} />
              {x.nome}
            </Link>
          ))}
        </nav>
      </div>
    </PaginaFerramenta>
  );
}
