import { formatNumber } from "@/lib/format";
import type { ItemCalculation } from "@/types/domain";

/** Parcelas de cada cômodo ou elemento, soma antes do arredondamento e critério usado no total da obra. */
export function CalculationMemory({ calculation }: { calculation: ItemCalculation }) {
  const { parcels, unit, reserve } = calculation;
  const reserved = parcels.filter((parcel) => (parcel.reserve_boxes ?? 0) > 0);
  return (
    <div className="rounded-md border border-[#E2E8F0] bg-white p-3 text-xs text-[#475569]">
      <ul className="divide-y divide-[#E2E8F0]">
        {/* Um cômodo pode ter duas parcelas do mesmo item: a do forro e a da parede de drywall */}
        {parcels.map((parcel, index) => (
          <li key={`${parcel.room_id}-${index}`} className="py-2 first:pt-0">
            <div className="flex flex-wrap items-baseline justify-between gap-x-4">
              <span className="font-semibold text-[#0F172A] break-words min-w-0">
                {parcel.room_name}
                {!parcel.parts?.length && (
                  <span className="font-medium text-[#64748B]">
                    {" "}
                    · perda {formatNumber(parcel.loss_pct)}%
                  </span>
                )}
              </span>
              <span className="font-bold font-mono-metric text-[#0F172A] whitespace-nowrap">
                {formatNumber(parcel.subtotal, 4)} {parcel.unit}
              </span>
            </div>
            {parcel.parts?.length ? (
              <ul className="mt-1 space-y-1 border-l-2 border-[#E2E8F0] pl-2">
                {parcel.parts.map((part) => (
                  <li key={part.label}>
                    <span className="font-medium text-[#334155]">{part.label}</span>
                    <span className="text-[#64748B]"> · perda {formatNumber(part.loss_pct)}%</span>
                    <div className="font-mono-metric break-words">{part.formula}</div>
                  </li>
                ))}
              </ul>
            ) : (
              <div className="mt-0.5 font-mono-metric break-words">{parcel.formula}</div>
            )}
            {!!parcel.water_liters && (
              <div className="mt-1 text-[#0F766E]">
                {/* Sem cômodo, a parcela é do concreto */}
                {parcel.room_id ? "Água estimada do contrapiso" : "Água estimada"}:{" "}
                {formatNumber(parcel.water_liters, 1)} L
              </div>
            )}
          </li>
        ))}
      </ul>
      <div className="border-t border-[#CBD5E1] pt-2 flex flex-wrap items-baseline justify-between gap-x-4">
        <span className="font-semibold text-[#0F172A]">Soma antes de arredondar</span>
        <span className="font-bold font-mono-metric text-[#0F172A] whitespace-nowrap">
          {formatNumber(calculation.unrounded_quantity, 4)} {unit}
        </span>
      </div>
      <div className="mt-1">{calculation.rounding}</div>
      {calculation.water_note && <div className="mt-1 text-[#0F766E]">{calculation.water_note}</div>}
      {calculation.sand_note && <div className="mt-1 text-[#0F766E]">{calculation.sand_note}</div>}
      {calculation.estimate_note && <div className="mt-1 text-[#92400E]">{calculation.estimate_note}</div>}
      {reserve && (
        <div className="mt-2 border-t border-[#CBD5E1] pt-2">
          <div className="font-semibold text-[#0F172A]">Reserva técnica (à parte da perda)</div>
          <ul>
            {reserved.map((parcel, index) => (
              <li key={parcel.room_id ?? index} className="flex items-baseline justify-between gap-x-4">
                <span className="min-w-0 break-words">{parcel.room_name}</span>
                <span className="font-mono-metric whitespace-nowrap">
                  + {parcel.reserve_boxes} {parcel.reserve_boxes === 1 ? "caixa" : "caixas"}
                </span>
              </li>
            ))}
          </ul>
          <div className="mt-1 font-semibold text-[#0F172A]">{reserve}</div>
        </div>
      )}
    </div>
  );
}
