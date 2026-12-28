"use client";

import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import Link from "next/link";
import { ArrowLeft, Wall } from "@phosphor-icons/react";
import { useAuth } from "@/components/AuthProvider";
import { LegalFooter } from "@/components/legal/LegalFooter";
import { LegalSection } from "@/components/legal/LegalSection";
import { LegalTextRenderer } from "@/components/legal/LegalTextRenderer";
import { TechnicalFacts } from "@/components/legal/TechnicalFacts";
import { api } from "@/lib/api";
import { safeHttpUrl } from "@/lib/legal";
import { usePublicConfig } from "@/lib/publicConfig";
import type { LegalMetadata, PublicLegal } from "@/types/domain";

export { LegalSection };

const BACK = "inline-flex items-center gap-1.5 text-sm font-medium text-[#C2410C] hover:text-[#9A3412]";
const CONTACT_LINK =
  "font-medium text-[#C2410C] underline underline-offset-2 [overflow-wrap:anywhere] hover:text-[#9A3412]";

/** Responsável e versão da mesma resposta que trouxe o texto. */
const LegalContext = createContext<LegalMetadata | null>(null);

interface LegalPageProps {
  document: "terms" | "privacy";
  title: string;
  intro: string;
  /** Texto padrão, usado quando não há um personalizado no painel. */
  children: ReactNode;
}

/** Página de texto fora do AppShell: abre sem conta e não consulta a sessão. */
export function LegalPage({ document, title, intro, children }: LegalPageProps) {
  // Só existe para quem veio de dentro do sistema: aqui a sessão não é consultada
  const { user } = useAuth();
  const config = usePublicConfig();
  const [legal, setLegal] = useState<PublicLegal | null>(null);
  const [status, setStatus] = useState<"loading" | "ready" | "failed">("loading");

  useEffect(() => {
    let active = true;
    api
      .legal()
      .then((loaded) => {
        if (!active) return;
        setLegal(loaded);
        setStatus(loaded ? "ready" : "failed");
      })
      .catch(() => {
        if (active) setStatus("failed");
      });
    return () => {
      active = false;
    };
  }, []);

  const metadata = legal ?? config;
  const custom = document === "terms" ? legal?.terms_body : legal?.privacy_body;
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
            {metadata?.legal_version && (
              <p className="text-sm text-[#64748B] [overflow-wrap:anywhere]">Versão vigente: {metadata.legal_version}</p>
            )}
          </div>
          <LegalContext.Provider value={metadata}>
            {status === "loading" ? (
              // Sem mostrar o texto padrão antes: ele pode não ser o que vale neste site
              <p role="status" className="text-sm text-[#475569]">
                Carregando o texto vigente...
              </p>
            ) : custom ? (
              <>
                <LegalTextRenderer text={custom} />
                <LegalSection title="Responsável e contato">
                  <LegalContact />
                </LegalSection>
                <TechnicalFacts />
              </>
            ) : (
              <>
                {status === "failed" && (
                  <p
                    role="alert"
                    className="rounded-md border border-[#FDE68A] bg-[#FFFBEB] px-3.5 py-2.5 text-sm text-[#92400E]"
                  >
                    Não foi possível confirmar se este site usa um texto próprio. Abaixo está o texto padrão do
                    sistema. Atualize a página para tentar de novo.
                  </p>
                )}
                {children}
              </>
            )}
          </LegalContext.Provider>
        </article>
      </main>

      <footer className="border-t border-[#E2E8F0] bg-white py-4">
        <LegalFooter className="mx-auto max-w-4xl px-4 sm:px-6" />
      </footer>
    </div>
  );
}

/** Responsável e contato, lidos do servidor. Sem configuração, um texto neutro no lugar de campos vazios. */
export function LegalContact() {
  const legal = useContext(LegalContext);
  const email = legal?.legal_contact_email;
  const url = safeHttpUrl(legal?.legal_contact_url);
  return (
    <>
      {legal?.legal_operator_name && (
        <p className="[overflow-wrap:anywhere]">
          Responsável por este site: <strong>{legal.legal_operator_name}</strong>
          {legal.legal_document && ` (${legal.legal_document})`}.
        </p>
      )}
      {!legal?.legal_operator_name && legal?.legal_document && (
        <p>Documento do responsável por este site: {legal.legal_document}.</p>
      )}
      {email && (
        <p>
          Contato:{" "}
          <a href={`mailto:${email}`} className={CONTACT_LINK}>
            {email}
          </a>
          .
        </p>
      )}
      {url && (
        <p>
          Canal de contato:{" "}
          <a href={url} target="_blank" rel="noopener noreferrer" className={CONTACT_LINK}>
            {url}
          </a>
        </p>
      )}
      {!email && !url && (
        <p>Para falar com o responsável, procure o administrador que forneceu o acesso ou o endereço deste site.</p>
      )}
    </>
  );
}
