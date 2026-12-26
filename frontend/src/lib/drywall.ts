import type { BoardSize, BoardType, PerimeterProfile } from "@/types/domain";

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
