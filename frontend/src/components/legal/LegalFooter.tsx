"use client";

import Link from "next/link";
import { safeHttpUrl } from "@/lib/legal";
import { usePublicConfig } from "@/lib/publicConfig";

const LINK = "font-medium text-[#475569] underline-offset-2 hover:text-[#0F172A] hover:underline";

interface LegalFooterProps {
  /** Alinhamento e margens, conforme a tela. */
  className?: string;
  /** Nas telas com formulário: abre em outra aba, para não perder o que foi digitado. */
  newTab?: boolean;
}

/** Links legais e responsável pela instância. O que não estiver configurado no servidor não aparece. */
export function LegalFooter({ className = "", newTab = false }: LegalFooterProps) {
  const config = usePublicConfig();
  const operator = [config?.legal_operator_name, config?.legal_document].filter(Boolean).join(" · ");
  const contactUrl = safeHttpUrl(config?.legal_contact_url);
  const target = newTab ? { target: "_blank", rel: "noopener" } : {};
  return (
    <div className={`flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-[#64748B] ${className}`}>
      <nav aria-label="Informações legais" className="flex gap-x-4">
        <Link href="/privacidade" className={LINK} {...target}>
          Privacidade
        </Link>
        <Link href="/termos" className={LINK} {...target}>
          Termos e cookies
        </Link>
      </nav>
      {operator && <span className="min-w-0 [overflow-wrap:anywhere]">{operator}</span>}
      {config?.legal_contact_email && (
        <a href={`mailto:${config.legal_contact_email}`} className={`min-w-0 [overflow-wrap:anywhere] ${LINK}`}>
          {config.legal_contact_email}
        </a>
      )}
      {contactUrl && (
        <a href={contactUrl} target="_blank" rel="noopener noreferrer" className={LINK}>
          Canal de contato
        </a>
      )}
    </div>
  );
}
