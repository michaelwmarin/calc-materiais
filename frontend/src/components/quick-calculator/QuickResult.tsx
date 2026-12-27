import { useState } from "react";
import Link from "next/link";
import { Info, WarningCircle } from "@phosphor-icons/react";
import { CopyWhatsAppButton } from "@/components/CopyWhatsAppButton";
import { ManualCopy } from "@/components/ManualCopy";
import { formatNumber } from "@/lib/format";
import type { PublicCalculation, PublicMaterial } from "@/types/domain";

function Material({ item }: { item: PublicMaterial }) {
  return (
    <li className="space-y-1 px-4 py-3 text-sm">
      <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-0.5">
        <span className="min-w-0 break-words font-medium text-[#0F172A]">{item.material}</span>
        <span className="font-bold font-mono-metric text-[#C2410C]">{item.quantity_text}</span>
      </div>
      <div className="break-words text-[#475569]">{item.specification}</div>
      {item.packaging_note && (
        <div className="text-xs font-semibold text-[#0F766E]">Compra sugerida: {item.packaging_note}</div>
      )}
      {item.formula && (
        <details className="text-xs text-[#475569]">
          <summary className="w-fit cursor-pointer py-1 font-medium text-[#64748B] hover:text-[#C2410C]">
            Ver cálculo<span className="sr-only">: {item.material}</span>
          </summary>
          <div className="mt-1 space-y-1 border-l-2 border-[#E2E8F0] pl-3">
            <div className="break-words font-mono-metric">{item.formula}</div>
            {item.rounding && <div className="break-words">{item.rounding}</div>}
          </div>
        </details>
      )}
    </li>
  );
}

interface QuickResultProps {
  result: PublicCalculation;
  allowRegistration: boolean;
}

export function QuickResult({ result, allowRegistration }: QuickResultProps) {
  const [showManualCopy, setShowManualCopy] = useState(false);
  const { room, stages, whatsapp_text: whatsappText } = result;
  const areas = [
    { label: "Paredes, sem os vãos", value: room.wall_area_m2 },
    { label: "Vãos descontados", value: room.openings_area_m2 },
    ...(room.surface_type === "AMBIENTE" ? [{ label: "Piso", value: room.floor_area_m2 }] : []),
  ];

  return (
    <>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="min-w-0 break-words text-lg font-bold text-[#0F172A]">Materiais: {room.name}</h2>
        {whatsappText && <CopyWhatsAppButton text={whatsappText} onBlocked={() => setShowManualCopy(true)} />}
      </div>
      {showManualCopy && whatsappText && (
        <ManualCopy text={whatsappText} onClose={() => setShowManualCopy(false)} />
      )}

      <dl className="grid grid-cols-2 gap-3 sm:grid-cols-3">
        {areas.map(({ label, value }) => (
          <div key={label} className="rounded-lg border border-[#E2E8F0] bg-white p-4">
            <dt className="text-xs font-medium text-[#64748B]">{label}</dt>
            <dd className="mt-1 text-xl font-bold font-mono-metric text-[#0F172A]">{formatNumber(value)} m²</dd>
          </div>
        ))}
      </dl>

      {stages.length === 0 && (
        <p className="rounded-lg border border-dashed border-[#CBD5E1] bg-white p-8 text-center text-sm text-[#475569]">
          Nenhum material calculado. Ative ao menos um módulo no formulário, como Alvenaria ou Pintura.
        </p>
      )}
      {stages.map(({ stage, label, items }) => (
        <div key={stage} className="overflow-hidden rounded-lg border border-[#E2E8F0] bg-white">
          <div className="flex items-center justify-between gap-3 border-b border-[#E2E8F0] bg-[#F8FAFC] px-4 py-3">
            <h3 className="text-sm font-bold text-[#0F172A]">{label}</h3>
            <span className="whitespace-nowrap text-xs font-medium text-[#64748B]">
              {items.length} {items.length === 1 ? "item" : "itens"}
            </span>
          </div>
          <ul className="divide-y divide-[#E2E8F0]">
            {items.map((item, index) => (
              <Material key={`${item.material}-${index}`} item={item} />
            ))}
          </ul>
        </div>
      ))}

      {result.cement_note && (
        <p className="flex items-start gap-3 rounded-lg border border-[#99F6E4] bg-[#F0FDFA] p-4 text-sm text-[#115E59]">
          <Info size={18} className="mt-0.5 shrink-0 text-[#0F766E]" />
          {result.cement_note}
        </p>
      )}
      <p className="flex items-start gap-3 rounded-lg border border-[#FDE68A] bg-[#FFFBEB] p-4 text-sm text-[#92400E]">
        <WarningCircle size={18} className="mt-0.5 shrink-0" />
        {result.disclaimer}
      </p>
      <p className="text-sm text-[#475569]">
        Quer salvar obras, comparar cenários e acompanhar as compras?{" "}
        <Link href="/login" className="font-medium text-[#C2410C] hover:text-[#9A3412]">
          Entrar
        </Link>
        {allowRegistration && (
          <>
            {" ou "}
            <Link href="/cadastro" className="font-medium text-[#C2410C] hover:text-[#9A3412]">
              Criar conta
            </Link>
          </>
        )}
      </p>
    </>
  );
}
