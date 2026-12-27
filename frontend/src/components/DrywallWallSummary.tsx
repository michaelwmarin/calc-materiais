import { Bars } from "@/components/DrywallCeilingSummary";
import { BOARD_SIZES } from "@/lib/drywall";
import { formatNumber } from "@/lib/format";
import type { DrywallWallResult } from "@/types/domain";

interface DrywallWallSummaryProps {
  result: DrywallWallResult;
  /** O cômodo também calcula alvenaria. */
  hasMasonry: boolean;
}

/** Quadro do cômodo com a parede de drywall. */
export function DrywallWallSummary({ result, hasMasonry }: DrywallWallSummaryProps) {
  const { boards_per_face: perFace, profile_bar_m: bar } = result;
  return (
    <div className="rounded-md border border-[#E2E8F0] bg-[#F8FAFC] p-3.5 space-y-1.5 text-xs">
      <div className="font-bold text-[#0F172A]">
        Parede de Drywall (Chapa {result.board_type} · {perFace} {perFace === 1 ? "chapa" : "chapas"} por face ·
        montantes a cada {formatNumber(result.stud_spacing_cm)} cm · perda {formatNumber(result.loss_pct)}%)
      </div>
      <div className="font-mono-metric text-[#334155]">
        {formatNumber(result.length_m)} × {formatNumber(result.height_m)} m, <strong>{formatNumber(result.area_m2)} m²</strong>{" "}
        por face →{" "}
        <strong>
          {result.boards_count} {result.boards_count === 1 ? "chapa" : "chapas"}
        </strong>{" "}
        de {BOARD_SIZES[result.board_size]}
      </div>
      <div className="font-mono-metric text-[#334155]">
        Guias de {result.profile_mm} mm: <Bars count={result.guides_bars_count} length={bar} /> · Montantes:{" "}
        <Bars count={result.studs_bars_count} length={bar} /> ({result.studs_count} peças de{" "}
        {formatNumber(result.height_m)} m)
      </div>
      <div className="font-mono-metric text-[#334155]">
        Parafusos GN25: {Math.ceil(result.screws)} un
        {result.long_screws > 0 && ` · GN35: ${Math.ceil(result.long_screws)} un`} · Metal-metal:{" "}
        {Math.ceil(result.metal_screws)} un
        {result.tape_m > 0 &&
          ` · Fita: ${formatNumber(result.tape_m, 1)} m · Massa: ${formatNumber(result.compound_kg, 1)} kg`}
        {result.insulation_m2 > 0 && ` · Lã: ${formatNumber(result.insulation_m2, 1)} m²`}
      </div>
      {hasMasonry && result.source === "SUPERFICIE" && (
        <p className="font-medium text-[#92400E]">
          A alvenaria também está ligada nas mesmas paredes: a lista soma os dois materiais.
        </p>
      )}
      <p className="text-[#475569]">
        Estimativa com consumos de referência: não substitui o projeto executivo, estrutural ou acústico.
      </p>
    </div>
  );
}
