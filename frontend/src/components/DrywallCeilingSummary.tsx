import { BOARD_SIZES, PERIMETER_PROFILES } from "@/lib/drywall";
import { formatNumber } from "@/lib/format";
import type { DrywallCeilingResult } from "@/types/domain";

function Bars({ count, length }: { count: number; length: number }) {
  return (
    <>
      <strong>
        {count} {count === 1 ? "barra" : "barras"}
      </strong>{" "}
      de {formatNumber(length)} m
    </>
  );
}

/** Quadro do cômodo com o forro de drywall. */
export function DrywallCeilingSummary({ result }: { result: DrywallCeilingResult }) {
  return (
    <div className="rounded-md border border-[#E2E8F0] bg-[#F8FAFC] p-3.5 space-y-1.5 text-xs">
      <div className="font-bold text-[#0F172A]">
        Forro de Drywall (Chapa {result.board_type} · {PERIMETER_PROFILES[result.perimeter_profile]} · perda{" "}
        {formatNumber(result.loss_pct)}%)
      </div>
      <div className="font-mono-metric text-[#334155]">
        Teto: <strong>{formatNumber(result.ceiling_area_m2)} m²</strong> →{" "}
        <strong>
          {result.boards_count} {result.boards_count === 1 ? "chapa" : "chapas"}
        </strong>{" "}
        de {BOARD_SIZES[result.board_size]}
      </div>
      <div className="font-mono-metric text-[#334155]">
        F530: <Bars count={result.f530_bars_count} length={result.f530_bar_m} /> ·{" "}
        {PERIMETER_PROFILES[result.perimeter_profile]}:{" "}
        <Bars count={result.perimeter_bars_count} length={result.perimeter_bar_m} />
      </div>
      <div className="font-mono-metric text-[#334155]">
        Tirantes: {result.hangers_count} un · Parafusos GN25: {result.screws_count} un
        {result.tape_m > 0 &&
          ` · Fita: ${formatNumber(result.tape_m, 1)} m · Massa: ${formatNumber(result.compound_kg, 1)} kg`}
      </div>
      <p className="text-[#475569]">Consumos de referência, editáveis no cômodo: confira a ficha do fabricante.</p>
    </div>
  );
}
