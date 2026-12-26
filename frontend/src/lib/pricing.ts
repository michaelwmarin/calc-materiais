import { parseDecimal } from "@/lib/format";
import type { ComparisonRow } from "@/types/domain";

/** Preços digitados na comparação: existem só na tela, nunca vão para o servidor. */
export type Prices = Record<string, string>;
export type Side = "a" | "b";

export interface PriceField {
  key: string;
  unit: string;
  /** null: o mesmo preço vale para os dois lados. */
  side: Side | null;
}

const SIDES: Side[] = ["a", "b"];

function priceKey(row: ComparisonRow, side: Side, unit: string): string {
  return row.same_product ? `${row.key}|${unit}` : `${side}|${row[side]?.item_key}|${unit}`;
}

/** Um campo por embalagem; produtos diferentes têm preços separados em A e B. */
export function priceFields(row: ComparisonRow): PriceField[] {
  const fields = new Map<string, PriceField>();
  for (const side of SIDES) {
    for (const { unit } of row[side]?.packages ?? []) {
      const key = priceKey(row, side, unit);
      fields.set(key, { key, unit, side: row.same_product ? null : side });
    }
  }
  return [...fields.values()];
}

export function isInvalidPrice(text: string | undefined): boolean {
  return !!text?.trim() && parseDecimal(text) === null;
}

/** Custo de um lado em centavos: 0 se ele não usa o item, null se falta algum preço. */
function sideCents(row: ComparisonRow, side: Side, prices: Prices): number | null {
  let cents = 0;
  for (const { unit, quantity } of row[side]?.packages ?? []) {
    const price = parseDecimal(prices[priceKey(row, side, unit)] ?? "");
    if (price === null) return null;
    // O épsilon evita que 1,005 vire 1,00 pela representação binária
    cents += Math.round(quantity * Number(price) * 100 + 1e-6);
  }
  return cents;
}

export interface RowCost {
  a: number | null;
  b: number | null;
  /** Os dois lados têm preço: só assim o item entra no total. */
  complete: boolean;
}

export function rowCost(row: ComparisonRow, prices: Prices): RowCost {
  const a = sideCents(row, "a", prices);
  const b = sideCents(row, "b", prices);
  return { a, b, complete: a !== null && b !== null };
}

export interface PriceTotals {
  a: number;
  b: number;
  difference: number;
  differencePct: number | null;
  priced: number;
  items: number;
}

/** Soma só os itens com preço nos dois lados, para a diferença não comparar coisas desiguais. */
export function priceTotals(rows: ComparisonRow[], prices: Prices): PriceTotals {
  const costs = rows.map((row) => rowCost(row, prices)).filter((cost) => cost.complete);
  const a = costs.reduce((sum, cost) => sum + (cost.a ?? 0), 0);
  const b = costs.reduce((sum, cost) => sum + (cost.b ?? 0), 0);
  return {
    a,
    b,
    difference: b - a,
    differencePct: a > 0 ? ((b - a) / a) * 100 : null,
    priced: costs.length,
    items: rows.length,
  };
}
