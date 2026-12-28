"use client";

import type { ReactNode } from "react";
import Link from "next/link";
import { ArrowLeft, Wall } from "@phosphor-icons/react";
import { useAuth } from "@/components/AuthProvider";
import { LegalFooter } from "@/components/legal/LegalFooter";
import { usePublicConfig } from "@/lib/publicConfig";

const BACK = "inline-flex items-center gap-1.5 text-sm font-medium text-[#C2410C] hover:text-[#9A3412]";

/** Página de texto fora do AppShell: abre sem conta e não consulta a sessão. */
export function LegalPage({ title, intro, children }: { title: string; intro: string; children: ReactNode }) {
  // Só existe para quem veio de dentro do sistema: aqui a sessão não é consultada
  const { user } = useAuth();
  const config = usePublicConfig();
  return (
    <div className="flex min-h-[100dvh] flex-col bg-[#F6F7F8]">
      <header className="border-b border-[#E2E8F0] bg-white">
        <div className="mx-auto flex h-16 max-w-4xl items-center gap-2.5 px-4 sm:px-6">
          <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-md bg-[#C2410C] text-white">
            <Wall size={20} weight="bold" />
          </span>
          <span className="text-base font-bold text-[#0F172A]">CalcMateriais</span>
        </div>
      </header>

      <main className="mx-auto w-full max-w-4xl flex-1 space-y-6 px-4 py-6 sm:px-6 sm:py-8">
        <nav aria-label="Voltar" className="flex flex-wrap gap-x-6 gap-y-2">
          <Link href={user ? "/obras" : "/login"} className={BACK}>
            <ArrowLeft size={16} />
            {user ? "Minhas obras" : "Ir para o login"}
          </Link>
          {config?.public_calculator_enabled && (
            <Link href="/calcular" className={BACK}>
              Calculadora rápida
            </Link>
          )}
        </nav>
        <article className="space-y-8 rounded-lg border border-[#CBD5E1] bg-white p-5 sm:p-8">
          <div className="space-y-2">
            <h1 className="text-2xl font-bold tracking-tight text-[#0F172A]">{title}</h1>
            <p className="max-w-[70ch] text-sm leading-relaxed text-[#475569]">{intro}</p>
            {config?.legal_version && (
              <p className="text-sm text-[#64748B]">Versão vigente: {config.legal_version}</p>
            )}
          </div>
          {children}
        </article>
      </main>

      <footer className="border-t border-[#E2E8F0] bg-white py-4">
        <LegalFooter className="mx-auto max-w-4xl px-4 sm:px-6" />
      </footer>
    </div>
  );
}

export function LegalSection({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="space-y-3">
      <h2 className="text-lg font-semibold text-[#0F172A]">{title}</h2>
      <div className="max-w-[70ch] space-y-3 text-sm leading-relaxed text-[#334155] [&_li]:pl-1 [&_strong]:font-semibold [&_strong]:text-[#0F172A] [&_ul]:list-disc [&_ul]:space-y-1.5 [&_ul]:pl-5">
        {children}
      </div>
    </section>
  );
}

/** Responsável e contato, lidos do servidor. Sem configuração, um texto neutro no lugar de campos vazios. */
export function LegalContact() {
  const config = usePublicConfig();
  const email = config?.legal_contact_email;
  return (
    <>
      {config?.legal_operator_name && (
        <p>
          Responsável por este site: <strong>{config.legal_operator_name}</strong>
          {config.legal_document && ` (${config.legal_document})`}.
        </p>
      )}
      {!config?.legal_operator_name && config?.legal_document && (
        <p>Documento do responsável por este site: {config.legal_document}.</p>
      )}
      {email ? (
        <p>
          Contato:{" "}
          <a
            href={`mailto:${email}`}
            className="font-medium text-[#C2410C] underline underline-offset-2 [overflow-wrap:anywhere] hover:text-[#9A3412]"
          >
            {email}
          </a>
          .
        </p>
      ) : (
        <p>Para falar com o responsável, procure o administrador que forneceu o acesso ou o endereço deste site.</p>
      )}
    </>
  );
}
