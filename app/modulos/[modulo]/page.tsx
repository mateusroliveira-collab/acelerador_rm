import { notFound } from "next/navigation";
import { MODULOS, POR_CHAVE, ehModulo } from "../../lib/modulos";
import { PaginaModulo } from "./PaginaModulo";

export function generateStaticParams() {
  return MODULOS.map((m) => ({ modulo: m.chave }));
}

export async function generateMetadata({ params }: { params: Promise<{ modulo: string }> }) {
  const { modulo } = await params;
  return { title: ehModulo(modulo) ? `${POR_CHAVE[modulo].nome} · Aceleradores RM` : "Módulo" };
}

export default async function Page({ params }: { params: Promise<{ modulo: string }> }) {
  const { modulo } = await params;
  if (!ehModulo(modulo)) notFound();
  return <PaginaModulo chave={modulo} />;
}
