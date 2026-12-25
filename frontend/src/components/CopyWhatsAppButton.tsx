"use client";

import { useEffect, useState } from "react";
import { Check, WhatsappLogo } from "@phosphor-icons/react";
import { copyText } from "@/lib/clipboard";

interface CopyWhatsAppButtonProps {
  text: string | null;
  /** Chamado quando o navegador não deixa copiar, para oferecer a cópia manual. */
  onBlocked: () => void;
}

export function CopyWhatsAppButton({ text, onBlocked }: CopyWhatsAppButtonProps) {
  // Guarda o texto copiado: se a lista mudar, a confirmação some junto
  const [copiedText, setCopiedText] = useState<string | null>(null);
  const copied = copiedText !== null && copiedText === text;

  useEffect(() => {
    if (copiedText === null) {
      return;
    }
    const timer = setTimeout(() => setCopiedText(null), 2000);
    return () => clearTimeout(timer);
  }, [copiedText]);

  const handleCopy = async () => {
    if (!text) {
      return;
    }
    if (await copyText(text)) {
      setCopiedText(text);
    } else {
      onBlocked();
    }
  };

  return (
    <button
      type="button"
      onClick={() => void handleCopy()}
      disabled={!text}
      className="inline-flex items-center gap-1.5 rounded-md border border-[#CBD5E1] bg-white px-3.5 py-2 text-sm font-semibold text-[#0F172A] hover:bg-[#F1F5F9] whitespace-nowrap cursor-pointer disabled:cursor-not-allowed disabled:opacity-50"
    >
      {copied ? (
        <Check size={18} className="text-[#0F766E]" />
      ) : (
        <WhatsappLogo size={18} className="text-[#0F766E]" />
      )}
      <span aria-live="polite">{copied ? "Copiado!" : "Copiar para WhatsApp"}</span>
    </button>
  );
}
