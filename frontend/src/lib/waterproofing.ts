import type { WaterproofingSystem } from "@/types/domain";

export const WATERPROOFING_SYSTEMS: Record<WaterproofingSystem, string> = {
  ARGAMASSA_POLIMERICA: "Argamassa polimérica flexível",
  MANTA_ASFALTICA: "Manta asfáltica",
  MEMBRANA_ACRILICA: "Membrana acrílica líquida",
};

/** Nome da embalagem de cada sistema, no singular e no plural. */
export const WATERPROOFING_PACKAGES: Record<WaterproofingSystem, readonly [string, string]> = {
  ARGAMASSA_POLIMERICA: ["caixa", "caixas"],
  MANTA_ASFALTICA: ["rolo", "rolos"],
  MEMBRANA_ACRILICA: ["balde", "baldes"],
};
