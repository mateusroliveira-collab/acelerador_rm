"use client";

import { useId, useMemo, useState } from "react";
import {
  atendeFiltro,
  camposDosRegistros,
  definirCampo,
  removerCampos,
  semRepetidos,
  type ModoFiltro,
  type Registro,
} from "../lib/registros";
import { estilo } from "./ui";

/**
 * Ajustes do corpo antes do envio (POST/PUT) pelo Postman facilitado, para deixar o JSON que
 * veio de outra base "no ponto" para a base de destino: tirar campos, pôr o mesmo valor num
 * campo, selecionar só os registros que atendem a um filtro e tirar os repetidos.
 * Os ajustes mudam o corpo (dá para conferir e desfazer colando de novo); a troca de coligada
 * continua no próprio Postman.
 */

const MODOS: { valor: ModoFiltro; rotulo: string; usaValor: boolean }[] = [
  { valor: "igual", rotulo: "é igual a", usaValor: true },
  { valor: "diferente", rotulo: "é diferente de", usaValor: true },
  { valor: "contem", rotulo: "contém", usaValor: true },
  { valor: "vazio", rotulo: "está vazio", usaValor: false },
  { valor: "preenchido", rotulo: "está preenchido", usaValor: false },
];

const MAX_CHIPS = 300;

export function AjustesCorpo({
  registros,
  selecionados,
  onRegistros,
  onSelecionados,
  camposProtegidos = [],
}: {
  registros: Registro[];
  selecionados: Set<number>;
  /** Registros ajustados (mesma ordem; quando a quantidade muda, o Postman seleciona todos de novo). */
  onRegistros: (novos: Registro[]) => void;
  onSelecionados: (s: Set<number>) => void;
  /** Campos que não aparecem para "valor igual em todos" (ex.: a senha, que tem opção própria). */
  camposProtegidos?: string[];
}) {
  const [marcados, setMarcados] = useState<Set<string>>(new Set());
  const [campoValor, setCampoValor] = useState("");
  const [valor, setValor] = useState("");
  const [soSelecionados, setSoSelecionados] = useState(false);
  const [campoFiltro, setCampoFiltro] = useState("");
  const [modo, setModo] = useState<ModoFiltro>("igual");
  const [valorFiltro, setValorFiltro] = useState("");
  const [feito, setFeito] = useState<string | null>(null);

  const campos = useMemo(() => camposDosRegistros(registros), [registros]);
  const repetidos = useMemo(() => semRepetidos(registros).repetidos, [registros]);
  const usaValor = MODOS.find((m) => m.valor === modo)?.usaValor ?? true;
  const naoSelecionados = registros.length - selecionados.size;
  const listaCampos = useId();
  const { campo, rotulo, botaoSecundario: botaoSec } = estilo;

  function avisar(texto: string) {
    setFeito(texto);
  }

  function tirarCampos() {
    const lista = Array.from(marcados);
    if (!lista.length) return;
    onRegistros(registros.map((r) => removerCampos(r, lista)));
    setMarcados(new Set());
    avisar(`Tirei ${lista.join(", ")} de ${registros.length} registro(s) (também das tabelas filhas).`);
  }

  function aplicarValor() {
    const c = campoValor.trim();
    if (!c) return;
    const alvo = soSelecionados ? selecionados : null;
    let n = 0;
    onRegistros(
      registros.map((r, i) => {
        if (alvo && !alvo.has(i)) return r;
        n++;
        return definirCampo(r, c, valor);
      }),
    );
    avisar(`${c} = ${valor === "" ? "null" : `"${valor}"`} em ${n} registro(s).`);
  }

  function filtrar() {
    const c = campoFiltro.trim();
    if (!c) return;
    const s = new Set<number>();
    registros.forEach((r, i) => atendeFiltro(r, c, modo, valorFiltro) && s.add(i));
    onSelecionados(s);
    avisar(`${s.size} de ${registros.length} registro(s) atendem ao filtro: só eles ficaram selecionados.`);
  }

  function tirarNaoSelecionados() {
    if (!naoSelecionados) return;
    onRegistros(registros.filter((_, i) => selecionados.has(i)));
    avisar(`Tirei do corpo ${naoSelecionados} registro(s) não selecionado(s).`);
  }

  function tirarRepetidos() {
    const r = semRepetidos(registros);
    onRegistros(r.registros);
    avisar(`Tirei ${r.repetidos} registro(s) repetido(s).`);
  }

  return (
    <details className="mt-3 rounded-lg border border-line bg-paper p-3 text-xs">
      <summary className="cursor-pointer font-medium text-ink">
        Ajustar os registros antes do envio{" "}
        <span className="font-normal text-muted">(tirar campos, valor igual em todos, filtrar, tirar repetidos)</span>
      </summary>

      <datalist id={listaCampos}>
        {campos.map((c) => (
          <option key={c.campo} value={c.campo} />
        ))}
      </datalist>

      <div className="mt-3 space-y-4">
        {/* Tirar campos */}
        <div>
          <p className={`${rotulo} mb-1.5`}>
            Tirar campos de todos os registros: clique nos que não devem ir para a base de destino (ex.: um código que lá é
            outro, campos que o RM gera sozinho). O número é quantos registros têm o campo.
          </p>
          <div className="flex max-h-40 flex-wrap gap-1.5 overflow-auto">
            {campos.slice(0, MAX_CHIPS).map((c) => (
              <button
                key={c.campo}
                type="button"
                onClick={() =>
                  setMarcados((m) => {
                    const n = new Set(m);
                    if (n.has(c.campo)) n.delete(c.campo);
                    else n.add(c.campo);
                    return n;
                  })
                }
                aria-pressed={marcados.has(c.campo)}
                className={`rounded-full border px-2 py-0.5 font-mono text-[11px] transition ${
                  marcados.has(c.campo)
                    ? "border-red-400 bg-red-50 text-red-700 line-through dark:bg-red-950/40 dark:text-red-300"
                    : "border-line bg-surface text-ink hover:border-brand"
                }`}
              >
                {c.campo}
                {c.total !== registros.length && <span className="opacity-60"> ({c.total})</span>}
              </button>
            ))}
          </div>
          {campos.length > MAX_CHIPS && <p className="mt-1 text-muted">Mostrando {MAX_CHIPS} de {campos.length} campos.</p>}
          <button onClick={tirarCampos} disabled={!marcados.size} className={`${botaoSec} mt-2`}>
            Tirar {marcados.size || ""} campo(s) de todos
          </button>
        </div>

        {/* Valor igual em todos */}
        <div className="flex flex-wrap items-end gap-2">
          <label className="flex flex-col gap-1">
            <span className={rotulo}>Pôr o mesmo valor no campo</span>
            <input
              value={campoValor}
              onChange={(e) => setCampoValor(e.target.value.toUpperCase().replace(/\s/g, ""))}
              list={listaCampos}
              placeholder="ex.: CODFILIAL"
              className={`${campo} w-44 py-1 font-mono text-xs`}
            />
          </label>
          <label className="flex flex-col gap-1">
            <span className={rotulo}>valor (vazio = null)</span>
            <input value={valor} onChange={(e) => setValor(e.target.value)} className={`${campo} w-40 py-1 text-xs`} />
          </label>
          <label className="flex items-center gap-1.5 pb-1.5 text-ink">
            <input type="checkbox" checked={soSelecionados} onChange={(e) => setSoSelecionados(e.target.checked)} />
            só nos selecionados
          </label>
          <button
            onClick={aplicarValor}
            disabled={!campoValor.trim() || camposProtegidos.includes(campoValor.trim())}
            className={botaoSec}
          >
            Aplicar
          </button>
          {camposProtegidos.includes(campoValor.trim()) && (
            <span className="pb-1.5 text-muted">{campoValor} tem opção própria em Opções de envio.</span>
          )}
        </div>

        {/* Filtrar */}
        <div className="flex flex-wrap items-end gap-2">
          <label className="flex flex-col gap-1">
            <span className={rotulo}>Selecionar só os registros em que o campo</span>
            <input
              value={campoFiltro}
              onChange={(e) => setCampoFiltro(e.target.value.toUpperCase().replace(/\s/g, ""))}
              list={listaCampos}
              placeholder="ex.: CODCOLIGADA"
              className={`${campo} w-44 py-1 font-mono text-xs`}
            />
          </label>
          <select value={modo} onChange={(e) => setModo(e.target.value as ModoFiltro)} className={`${campo} w-auto py-1 text-xs`}>
            {MODOS.map((m) => (
              <option key={m.valor} value={m.valor}>
                {m.rotulo}
              </option>
            ))}
          </select>
          {usaValor && (
            <input
              value={valorFiltro}
              onChange={(e) => setValorFiltro(e.target.value)}
              placeholder="valor"
              className={`${campo} w-40 py-1 text-xs`}
            />
          )}
          <button onClick={filtrar} disabled={!campoFiltro.trim()} className={botaoSec}>
            Selecionar
          </button>
          <button onClick={tirarNaoSelecionados} disabled={!naoSelecionados} className={botaoSec}>
            Tirar do corpo os não selecionados ({naoSelecionados})
          </button>
        </div>

        {/* Repetidos */}
        <div className="flex flex-wrap items-center gap-2">
          <button onClick={tirarRepetidos} disabled={!repetidos} className={botaoSec}>
            Tirar repetidos ({repetidos})
          </button>
          <span className="text-muted">Registros iguais, campo a campo (comum ao juntar vários arquivos do mesmo GET).</span>
        </div>

        {feito && <p className="rounded-md bg-surface px-2 py-1.5 text-ink">{feito} Confira no corpo acima.</p>}
      </div>
    </details>
  );
}
