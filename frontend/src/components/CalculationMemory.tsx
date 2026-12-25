import { formatNumber } from "@/lib/format";
import type { ItemCalculation } from "@/types/domain";

/** Parcelas de cada cômodo, soma antes do arredondamento e critério usado no total da obra. */
export function CalculationMemory({ calculation }: { calculation: ItemCalculation }) {
  const { parcels, unit } = calculation;
  return (
    <div className="rounded-md border border-[#E2E8F0] bg-white p-3 text-xs text-[#475569]">
      <ul className="divide-y divide-[#E2E8F0]">
        {parcels.map((parcel) => (
          <li key={parcel.room_id} className="py-2 first:pt-0">
            <div className="flex flex-wrap items-baseline justify-between gap-x-4">
              <span className="font-semibold text-[#0F172A] break-words min-w-0">
                {parcel.room_name}
                <span className="font-medium text-[#64748B]">
                  {" "}
                  · perda {formatNumber(parcel.loss_pct)}%
                </span>
              </span>
              <span className="font-bold font-mono-metric text-[#0F172A] whitespace-nowrap">
                {formatNumber(parcel.subtotal, 4)} {parcel.unit}
              </span>
            </div>
            <div className="mt-0.5 font-mono-metric break-words">{parcel.formula}</div>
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
    </div>
  );
}
