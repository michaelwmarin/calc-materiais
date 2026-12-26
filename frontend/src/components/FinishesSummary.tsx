import { formatNumber } from "@/lib/format";
import type { FinishesResult, PiecesResult } from "@/types/domain";

function Pieces({ label, result }: { label: string; result: PiecesResult }) {
  return (
    <div className="font-mono-metric text-[#334155]">
      {label}:{" "}
      <strong>
        {result.unit === "METRO" ? `${formatNumber(result.length_m)} m` : `${result.quantity} un`}
      </strong>{" "}
      ({formatNumber(result.depth_cm)} cm de largura · perda {formatNumber(result.loss_pct)}%)
    </div>
  );
}

/** Quadro do cômodo com rodapé, soleiras e peitoris. */
export function FinishesSummary({ finishes }: { finishes: FinishesResult }) {
  const { baseboard, threshold, sill } = finishes;
  if (!baseboard && !threshold && !sill) return null;
  return (
    <div className="rounded-md border border-[#E2E8F0] bg-[#F8FAFC] p-3.5 space-y-1.5 text-xs">
      <div className="font-bold text-[#0F172A]">Rodapés, Soleiras e Peitoris</div>
      {baseboard && (
        <div className="font-mono-metric text-[#334155]">
          Rodapé: <strong>{formatNumber(baseboard.length_m)} m</strong> c/ perda
          {baseboard.bars_count !== null && (
            <>
              {" "}
              →{" "}
              <strong>
                {baseboard.bars_count} {baseboard.bars_count === 1 ? "barra" : "barras"}
              </strong>{" "}
              de {formatNumber(baseboard.bar_length_m)} m
            </>
          )}
          {baseboard.doors_source === "NENHUM" && " · sem desconto de portas"}
        </div>
      )}
      {threshold && <Pieces label="Soleiras" result={threshold} />}
      {sill && <Pieces label="Peitoris" result={sill} />}
    </div>
  );
}
