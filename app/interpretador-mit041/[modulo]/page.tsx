import { notFound } from "next/navigation";
import { POR_CHAVE, type ChaveModulo } from "../../lib/modulos";
import { Interpretador } from "./Interpretador";

// Cada um tem o seu interpretador (as regras ficam na API, em api/_lib/backoffice/).
const COM_INTERPRETADOR: ChaveModulo[] = ["patrimonio", "fiscal", "financeiro", "contabil"];

export function generateStaticParams() {
  return COM_INTERPRETADOR.map((modulo) => ({ modulo }));
}

export async function generateMetadata({ params }: { params: Promise<{ modulo: string }> }) {
  const { modulo } = await params;
  const m = POR_CHAVE[modulo as ChaveModulo];
  return { title: m ? `Interpretador MIT 041 · ${m.nome}` : "Interpretador MIT 041" };
}

export default async function Page({ params }: { params: Promise<{ modulo: string }> }) {
  const { modulo } = await params;
  if (!COM_INTERPRETADOR.includes(modulo as ChaveModulo)) notFound();
  return <Interpretador chave={modulo as ChaveModulo} />;
}
