import type { ReactNode } from "react";

/** Seção de um texto legal. Sem título, só os parágrafos, como na abertura de um texto personalizado. */
export function LegalSection({ title, children }: { title?: string; children: ReactNode }) {
  return (
    <section className="space-y-3">
      {title && <h2 className="text-lg font-semibold text-[#0F172A] [overflow-wrap:anywhere]">{title}</h2>}
      <div className="max-w-[70ch] space-y-3 text-sm leading-relaxed text-[#334155] [&_li]:pl-1 [&_strong]:font-semibold [&_strong]:text-[#0F172A] [&_ul]:list-disc [&_ul]:space-y-1.5 [&_ul]:pl-5">
        {children}
      </div>
    </section>
  );
}
