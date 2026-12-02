"use client";

import { PostmanRm } from "../components/PostmanRm";
import { PaginaFerramenta } from "../components/ui";

/**
 * Evento Contábil Automático: "Postman facilitado" focado no DataServer de
 * eventos contábeis. Puxa eventos de uma base (GET, completo com os itens),
 * junta com arquivos .json de outros lugares, troca a coligada se precisar e
 * envia para a base de destino -- tudo no formato JSON do GET do RM.
 */

const PASSOS = [
  {
    titulo: "Puxe",
    texto: (
      <>
        <strong>GET</strong> na base de origem. Em <em>Parâmetros</em>, marque &quot;Trazer completo&quot; para vir com os
        itens de débito e crédito. Depois, <strong>Usar como corpo</strong>.
      </>
    ),
  },
  {
    titulo: "Junte e ajuste",
    texto: (
      <>
        <strong>Anexar arquivos .json</strong> de outras bases (formato do GET), edite o JSON e, se a coligada for outra,
        use <strong>Trocar para a coligada</strong>.
      </>
    ),
  },
  {
    titulo: "Envie",
    texto: (
      <>
        <strong>POST</strong> para a base de destino: o que já existir é pulado (ou alterado). Teste com o primeiro antes
        de mandar todos.
      </>
    ),
  },
];

export default function EventoContabilAutomaticoPage() {
  return (
    <PaginaFerramenta
      titulo="Evento Contábil Automático"
      selo="usa o conector"
      descricao={
        <>
          Um Postman simplificado para os eventos contábeis do RM: consulte numa base, junte com arquivos JSON de outros
          lugares e envie para a base que quiser. As chamadas saem da <strong>sua máquina</strong>, pelo conector.
        </>
      }
    >
      <ol className="grid gap-3 sm:grid-cols-3">
        {PASSOS.map((p, n) => (
          <li key={p.titulo} className="flex gap-3 rounded-xl border border-line bg-surface p-4 shadow-sm">
            <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-action/15 text-xs font-bold text-action">
              {n + 1}
            </span>
            <div>
              <p className="font-display text-sm font-bold text-ink">{p.titulo}</p>
              <p className="mt-1 text-xs leading-relaxed text-muted">{p.texto}</p>
            </div>
          </li>
        ))}
      </ol>

      <div className="mt-6">
        <PostmanRm
          dataserverPadrao=""
          campoChavePadrao="CODCOLIGADA,CODEVENTO"
          metodoInicial="GET"
          permitirTrocarColigada
          lembrarComo="evento-contabil"
          nomeArquivo="eventos_contabeis"
        />
      </div>

      <details className="mt-6 rounded-xl border border-line bg-surface p-4 text-xs text-muted shadow-sm">
        <summary className="cursor-pointer font-display text-sm font-bold text-ink">Dicas</summary>
        <ul className="mt-3 list-disc space-y-1.5 pl-5">
          <li>
            <strong>DataServer:</strong> o nome que aparece no endereço do GET que você já usa
            (<code>/rmsrestdataserver/rest/&lt;NOME&gt;</code>). Fica lembrado neste navegador.
          </li>
          <li>
            <strong>Chave:</strong> o evento é coligada + código (<code>CODCOLIGADA,CODEVENTO</code>); no RM vira{" "}
            <code>1$_$1</code>. Para consultar um só, digite a chave assim no GET.
          </li>
          <li>
            <strong>Filtro:</strong> em Parâmetros, ex.: <code>filter=CODCOLIGADA = 1</code>.
          </li>
          <li>
            <strong>Contas, fórmulas e centros de custo</strong> precisam existir na base de destino; senão o RM recusa
            (erro 0007), e a tela explica o motivo.
          </li>
          <li>Para outros DataServers, troque o nome e o campo chave: a tela funciona com qualquer um.</li>
        </ul>
      </details>
    </PaginaFerramenta>
  );
}
