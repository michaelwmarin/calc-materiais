import type { ConstructionStage, UsageType } from "@/types/domain";

export const USAGE_LABELS: Record<UsageType, string> = {
  RESIDENCIAL: "Residencial",
  COMERCIAL: "Comercial",
  REFORMA: "Reforma",
};

export const STAGE_LABELS: Record<ConstructionStage, string> = {
  ALVENARIA: "Alvenaria",
  REVESTIMENTO_BASE: "Revestimento de Base",
  PISOS_AZULEJOS: "Pisos e Azulejos",
  PINTURA: "Pintura",
};

export function formatNumber(value: number, maxDecimals = 2): string {
  return new Intl.NumberFormat("pt-BR", {
    minimumFractionDigits: 0,
    maximumFractionDigits: maxDecimals,
  }).format(value);
}

export function formatDateTime(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) {
    return "";
  }
  return new Intl.DateTimeFormat("pt-BR", { dateStyle: "short", timeStyle: "medium" }).format(date);
}

export function formatDate(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) {
    return "";
  }
  return new Intl.DateTimeFormat("pt-BR", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
  }).format(date);
}

/** Texto decimal da API, como "0.35", no formato brasileiro. */
export function formatQuantity(value: string): string {
  return formatNumber(Number(value), 3);
}

export function formatMoney(value: string, maxDecimals = 2): string {
  return new Intl.NumberFormat("pt-BR", {
    style: "currency",
    currency: "BRL",
    maximumFractionDigits: maxDecimals,
  }).format(Number(value));
}

/** Data sem hora ("2026-01-10"): converter com Date poderia voltar um dia por causa do fuso. */
export function formatDay(day: string): string {
  return day.split("-").reverse().join("/");
}

/** "1.234,5" ou "1234.5" viram "1234.5". Devolve null para o que não é um número ou deixa dúvida. */
export function parseDecimal(text: string): string | null {
  const value = text.replace(/\s/g, "");
  if (value.includes(",")) {
    return /^(\d+|\d{1,3}(\.\d{3})+)?,\d+$/.test(value)
      ? value.replace(/\./g, "").replace(",", ".").replace(/^\./, "0.")
      : null;
  }
  // "1.500" pode ser mil e quinhentos ou um e meio
  if (/^[1-9]\d{0,2}(\.\d{3})+$/.test(value)) return null;
  return /^\d+(\.\d+)?$/.test(value) ? value : null;
}
