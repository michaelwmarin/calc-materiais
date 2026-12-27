import type {
  BoardSize,
  BoardType,
  DrywallProfile,
  DrywallTape,
  DrywallWallSource,
  InsulationType,
  MasonryConfig,
  PerimeterProfile,
  PlasterConfig,
} from "@/types/domain";

export const BOARD_TYPES: Record<BoardType, string> = {
  ST: "ST (standard, área seca)",
  RU: "RU (resistente à umidade)",
  RF: "RF (resistente ao fogo)",
};

export const BOARD_SIZES: Record<BoardSize, string> = {
  "120x180": "1,20 × 1,80 m",
  "120x240": "1,20 × 2,40 m",
};

export const PERIMETER_PROFILES: Record<PerimeterProfile, string> = {
  TABICA: "Tabica",
  CANTONEIRA: "Cantoneira",
};

export const INSULATION_TYPES: Record<InsulationType, string> = {
  VIDRO: "Lã de vidro",
  PET: "Lã de PET",
  ROCHA: "Lã de rocha",
};

export const PROFILES: Record<DrywallProfile, string> = { "48": "48 mm", "70": "70 mm", "90": "90 mm" };

export const TAPES: Record<DrywallTape, string> = { PAPEL: "Papel", TELADA: "Telada" };

export const WALL_SOURCES: Record<"AMBIENTE" | "MURO", Record<DrywallWallSource, string>> = {
  AMBIENTE: { SUPERFICIE: "Todas as paredes do cômodo", MANUAL: "Só um trecho (informar)" },
  MURO: { SUPERFICIE: "A divisória inteira", MANUAL: "Só um trecho (informar)" },
};

/** O que cobriria as mesmas paredes do drywall e, ligado junto, contaria material em dobro. */
export function wetWallModules(masonry: MasonryConfig, plaster: PlasterConfig): string[] {
  const names = [];
  if (masonry.enabled) names.push("alvenaria");
  if (plaster.enabled && plaster.chapisco.enabled) names.push("chapisco");
  if (plaster.enabled && plaster.reboco.enabled) names.push("reboco");
  return names;
}

/** Desliga só o que vai nas paredes: o contrapiso continua. */
export function withoutWetWalls(masonry: MasonryConfig, plaster: PlasterConfig) {
  return {
    masonry: { ...masonry, enabled: false },
    plaster: {
      ...plaster,
      enabled: plaster.enabled && plaster.contrapiso.enabled,
      chapisco: { ...plaster.chapisco, enabled: false },
      reboco: { ...plaster.reboco, enabled: false },
    },
  };
}
