import { useId } from "react";
import { formatMoney, formatNumber } from "@/lib/format";
import { isInvalidPrice, priceFields, rowCost, type Prices, type Side } from "@/lib/pricing";
import { STAGE_LABELS, type ConstructionStage } from "@/lib/stages";
import type { ComparedItem, ComparisonRow } from "@/types/domain";

interface MaterialDiffTableProps {
  rows: ComparisonRow[];
  /** Nome de cada lado, como "Cenário A" ou "Revisão 1". */
  labels: Record<Side, string>;
  /** Com preços, cada material ganha os campos por embalagem e o custo dos dois lados. */
  pricing?: { prices: Prices; onChange: (key: string, text: string) => void };
}

const COLUMNS = "lg:grid lg:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)_minmax(0,1fr)_minmax(0,0.9fr)] lg:gap-4";

const signed = (value: number, text: string) => (value > 0 ? `+${text}` : text);

function difference({ a, b, difference: amount, difference_pct: pct, same_product }: ComparisonRow) {
  if (!a) return { text: "Só em B", changed: true };
  if (!b) return { text: "Só em A", changed: true };
  if (amount === null) return { text: "Unidades diferentes", changed: true };
  if (amount === 0) return { text: same_product ? "Igual" : "Mesma quantidade", changed: !same_product };
  const percent = pct === null ? "" : ` (${signed(pct, formatNumber(pct, 1))}%)`;
  return { text: `${signed(amount, formatNumber(amount))}${percent}`, changed: true };
}

function Quantity({ item, label, cents }: { item: ComparedItem | null; label: string; cents?: number | null }) {
  return (
    <div className="min-w-0">
      <div className="text-[11px] font-semibold text-[#64748B] lg:sr-only">{label}</div>
      {item ? (
        <>
          <div className="break-words text-sm font-semibold font-mono-metric text-[#0F172A]">{item.quantity_text}</div>
          {item.packaging_note && <div className="text-xs text-[#475569]">{item.packaging_note}</div>}
          {cents !== undefined && (
            <div className="text-xs font-mono-metric text-[#0F766E]">
              {cents === null ? "sem preço" : formatMoney(String(cents / 100))}
            </div>
          )}
        </>
      ) : (
        <div className="text-sm text-[#64748B]">Não usa</div>
      )}
    </div>
  );
}

function PriceInputs({ row, pricing }: { row: ComparisonRow; pricing: NonNullable<MaterialDiffTableProps["pricing"]> }) {
  const id = useId();
  const { prices, onChange } = pricing;
  const cost = rowCost(row, prices);
  const fields = priceFields(row);
  const started = fields.some(({ key }) => prices[key]?.trim());
  return (
    <div className="col-span-full mt-2 rounded bg-[#F8FAFC] p-2.5">
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
        {fields.map(({ key, unit, side }, index) => {
          const invalid = isInvalidPrice(prices[key]);
          return (
            <div key={key} className="min-w-0 space-y-1">
              <label htmlFor={`${id}-${index}`} className="block text-[11px] font-medium text-[#475569]">
                R$ por {unit}
                {side && ` (${side.toUpperCase()})`}
              </label>
              <input
                id={`${id}-${index}`}
                type="text"
                inputMode="decimal"
                autoComplete="off"
                placeholder="0,00"
                value={prices[key] ?? ""}
                onChange={(e) => onChange(key, e.target.value)}
                aria-invalid={invalid}
                data-price={key}
                className="w-full rounded-md border border-[#CBD5E1] bg-white px-2.5 py-1.5 text-sm font-mono-metric aria-invalid:border-[#B91C1C]"
              />
              {invalid && <p className="text-[11px] font-medium text-[#B91C1C]">Use um valor como 38,90.</p>}
            </div>
          );
        })}
      </div>
      {started && !cost.complete && (
        <p className="mt-1.5 text-[11px] text-[#92400E]">Faltam preços: este item ainda não entra no total.</p>
      )}
    </div>
  );
}

function Material({ row }: { row: ComparisonRow }) {
  const { a, b } = row;
  const names = [...new Set([a?.material, b?.material])].filter(Boolean);
  const sides = [a, b].filter((item) => item !== null);
  const hasMemory = sides.some((item) => item.formula);
  return (
    <div className="min-w-0">
      <div className="break-words text-sm font-medium text-[#0F172A]">{names.join(" × ")}</div>
      <details className="text-xs text-[#475569]">
        <summary className="cursor-pointer text-[#0F766E]">{hasMemory ? "Memória" : "Detalhes"}</summary>
        {sides.map((item) => (
          <p key={item === a ? "a" : "b"} className="mt-1 break-words">
            <strong>{item === a ? "A" : "B"}:</strong>{" "}
            {[item.specification, item.formula, item.rounding].filter(Boolean).join(". ")}.
          </p>
        ))}
      </details>
    </div>
  );
}

/** Duas listas de materiais lado a lado. Não sabe de onde elas vêm nem guarda nada. */
export function MaterialDiffTable({ rows, labels, pricing }: MaterialDiffTableProps) {
  const stages = [...new Set(rows.map((row) => row.stage))] as ConstructionStage[];
  return (
    <div className="space-y-4">
      {stages.map((stage) => (
        <section key={stage} className="rounded-lg border border-[#E2E8F0] bg-white">
          <h3 className="border-b border-[#E2E8F0] px-4 py-2.5 text-sm font-bold text-[#0F172A]">
            {STAGE_LABELS[stage]}
          </h3>
          <div aria-hidden className={`hidden px-4 pt-2 text-[11px] font-semibold text-[#64748B] ${COLUMNS}`}>
            <span>Material</span>
            <span>{labels.a}</span>
            <span>{labels.b}</span>
            <span>Diferença (B − A)</span>
          </div>
          <ul className="divide-y divide-[#E2E8F0]">
            {rows
              .filter((row) => row.stage === stage)
              .map((row) => {
                const { text, changed } = difference(row);
                const cost = pricing && rowCost(row, pricing.prices);
                return (
                  <li key={row.key} data-row={row.key} className={`space-y-2 px-4 py-3 lg:space-y-0 ${COLUMNS}`}>
                    <Material row={row} />
                    <div className="grid grid-cols-2 gap-3 lg:contents">
                      <Quantity item={row.a} label={labels.a} cents={cost?.a} />
                      <Quantity item={row.b} label={labels.b} cents={cost?.b} />
                    </div>
                    <div className="min-w-0">
                      <span className="text-[11px] font-semibold text-[#64748B] lg:sr-only">Diferença (B − A): </span>
                      <span
                        data-difference=""
                        className={`text-sm font-mono-metric ${changed ? "font-semibold text-[#C2410C]" : "text-[#64748B]"}`}
                      >
                        {text}
                      </span>
                    </div>
                    {pricing && <PriceInputs row={row} pricing={pricing} />}
                  </li>
                );
              })}
          </ul>
        </section>
      ))}
    </div>
  );
}
