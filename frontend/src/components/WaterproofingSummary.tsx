import { formatNumber } from "@/lib/format";
import { WATERPROOFING_PACKAGES, WATERPROOFING_SYSTEMS } from "@/lib/waterproofing";
import type { WaterproofingResult } from "@/types/domain";

/** Quadro do cômodo com o sistema de impermeabilização e a proteção mecânica. */
export function WaterproofingSummary({ result }: { result: WaterproofingResult }) {
  const { protection, reinforcement } = result;
  const isSheet = result.system === "MANTA_ASFALTICA";
  const overlap = isSheet ? `sobreposição ${formatNumber((result.consumption_per_m2 - 1) * 100)}% · ` : "";
  const [one, many] = WATERPROOFING_PACKAGES[result.system];
  return (
    <div className="rounded-md border border-[#E2E8F0] bg-[#F8FAFC] p-3.5 space-y-1.5 text-xs">
      <div className="font-bold text-[#0F172A]">
        Impermeabilização ({WATERPROOFING_SYSTEMS[result.system]} · {overlap}perda {formatNumber(result.loss_pct)}%)
      </div>
      <div className="font-mono-metric text-[#334155]">
        Área: <strong>{formatNumber(result.area_m2)} m²</strong>
        {result.upturn_area_m2 > 0 &&
          ` · subida de ${formatNumber(result.upturn_height_m)} m: ${formatNumber(result.upturn_area_m2)} m²`}
        {result.extra_area_m2 > 0 && ` · extra: ${formatNumber(result.extra_area_m2)} m²`}
      </div>
      <div className="font-mono-metric text-[#334155]">
        {formatNumber(result.demand)} {result.demand_unit} →{" "}
        <strong>
          {result.packages_count} {result.packages_count === 1 ? one : many}
        </strong>{" "}
        de {formatNumber(result.package_size)} {result.demand_unit}
        {result.primer_liters > 0 && ` · Primer: ${formatNumber(result.primer_liters, 1)} L`}
      </div>
      {reinforcement && (
        <div className="font-mono-metric text-[#334155]">
          Tela de reforço: {formatNumber(reinforcement.demand_m2)} m² com perda de{" "}
          {formatNumber(reinforcement.loss_pct)}% →{" "}
          <strong>
            {reinforcement.rolls_count} {reinforcement.rolls_count === 1 ? "rolo" : "rolos"}
          </strong>{" "}
          de {formatNumber(reinforcement.roll_area_m2)} m²
        </div>
      )}
      {protection && (
        <div className="font-mono-metric text-[#334155]">
          Proteção mecânica: {formatNumber(protection.thickness_mm)} mm ·{" "}
          <strong>{formatNumber(protection.cement_kg, 1)} kg cim.</strong> ·{" "}
          <strong>{formatNumber(protection.sand_m3)} m³ areia</strong>
        </div>
      )}
    </div>
  );
}
