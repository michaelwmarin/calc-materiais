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
