import { useState } from "react";
import { MaterialDiffTable } from "@/components/MaterialDiffTable";
import { formatMoney, formatNumber } from "@/lib/format";
import { priceTotals, type Prices, type Side } from "@/lib/pricing";
import type { ComparisonResponse, ComparisonRow } from "@/types/domain";

interface ComparisonResultProps {
  result: ComparisonResponse;
  labels: Record<Side, string>;
  /** Sem isto, a tela não oferece o campo de preços. */
  pricing?: { prices: Prices; onChange: (update: (prices: Prices) => Prices) => void };
  /** Começa mostrando só as linhas com diferença. */
  startWithChanges?: boolean;
  emptyText?: string;
  equalText?: string;
}

const isEqual = (row: ComparisonRow) => row.same_product && row.difference === 0;

function Totals({ rows, prices, onClear }: { rows: ComparisonRow[]; prices: Prices; onClear: () => void }) {
  const { a, b, difference, differencePct, priced, items } = priceTotals(rows, prices);
  const money = (cents: number) => formatMoney(String(cents / 100));
  const sign = difference > 0 ? "+" : "";
  const totals = [
    { label: "Total estimado A", value: money(a) },
    { label: "Total estimado B", value: money(b) },
    {
      label: "Diferença (B − A)",
      value: `${sign}${money(difference)}${differencePct === null ? "" : ` (${sign}${formatNumber(differencePct, 1)}%)`}`,
    },
  ];
  return (
    <div data-totals="" className="space-y-3 rounded-lg border border-[#E2E8F0] bg-white p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-sm font-semibold text-[#0F172A]">
          {priced} de {items} {items === 1 ? "item" : "itens"} com preço informado
        </p>
        <button
          type="button"
          onClick={onClear}
          className="rounded-md border border-[#CBD5E1] px-2.5 py-1 text-xs font-medium text-[#0F172A] hover:bg-[#F1F5F9] cursor-pointer"
        >
          Limpar preços
        </button>
      </div>
      {priced > 0 && (
        <dl className="grid grid-cols-1 gap-2 sm:grid-cols-3">
          {totals.map(({ label, value }) => (
            <div key={label}>
              <dt className="text-xs text-[#475569]">{label}</dt>
              <dd className="font-mono-metric text-base font-bold text-[#0F172A]">{value}</dd>
            </div>
          ))}
        </dl>
      )}
      <p className="text-xs text-[#475569]">
        {priced > 0 && priced < items && "O total é parcial: soma só os itens com preço nos dois cenários. "}
        Os preços não são salvos e somem ao sair desta página. Não é um orçamento fechado.
      </p>
    </div>
  );
}

export function ComparisonResult({
  result,
  labels,
  pricing,
  startWithChanges = false,
  emptyText = "Nenhum módulo está ligado nestes cenários: não há materiais a comparar.",
  equalText = "Os dois cenários usam os mesmos materiais, nas mesmas quantidades.",
}: ComparisonResultProps) {
  const [onlyChanges, setOnlyChanges] = useState(startWithChanges);
  const [withPrices, setWithPrices] = useState(false);
  const { rows, stages } = result;
  if (rows.length === 0) {
    return <p className="text-sm text-[#475569]">{emptyText}</p>;
  }
  const options = [
    { label: "Mostrar só o que muda", checked: onlyChanges, setChecked: setOnlyChanges },
    ...(pricing ? [{ label: "Informar preços (opcional)", checked: withPrices, setChecked: setWithPrices }] : []),
  ];
  const shown = onlyChanges ? rows.filter((row) => !isEqual(row)) : rows;
  const notes = (["a", "b"] as const).filter((side) => result[side].cement_note);
  return (
    <div className="space-y-4">
      <ul className="flex flex-wrap gap-2 text-xs text-[#475569]">
        {stages.map(({ stage, label, items_a, items_b, changed }) => (
          <li key={stage} className="rounded-md border border-[#E2E8F0] bg-white px-2.5 py-1.5">
            <strong className="text-[#0F172A]">{label}</strong>: {items_a} em A, {items_b} em B,{" "}
            {changed === 0 ? "sem diferença" : `${changed} com diferença`}
          </li>
        ))}
      </ul>
      <div className="flex flex-wrap gap-x-5 gap-y-2">
        {options.map(({ label, checked, setChecked }) => (
          <label key={label} className="inline-flex items-center gap-2 text-sm font-medium text-[#0F172A] cursor-pointer">
            <input
              type="checkbox"
              checked={checked}
              onChange={(e) => setChecked(e.target.checked)}
              className="h-4 w-4 accent-[#C2410C]"
            />
            {label}
          </label>
        ))}
      </div>
      {pricing && withPrices && (
        <Totals rows={rows} prices={pricing.prices} onClear={() => pricing.onChange(() => ({}))} />
      )}
      {shown.length === 0 ? (
        <p className="text-sm text-[#475569]">{equalText}</p>
      ) : (
        <MaterialDiffTable
          rows={shown}
          labels={labels}
          pricing={
            pricing && withPrices
              ? {
                  prices: pricing.prices,
                  onChange: (key, text) => pricing.onChange((prev) => ({ ...prev, [key]: text })),
                }
              : undefined
          }
        />
      )}
      {notes.map((side) => (
        <p key={side} className="rounded-md border border-[#FDE68A] bg-[#FFFBEB] px-3 py-2 text-xs text-[#92400E]">
          <strong>{side.toUpperCase()}:</strong> {result[side].cement_note}
        </p>
      ))}
    </div>
  );
}
