/** Etapas da obra, na ordem construtiva: espelho de backend/app/services/stages.py. */
export const STAGE_LABELS = {
  ALVENARIA: "Alvenaria",
  REVESTIMENTO_BASE: "Revestimento de Base",
  PISOS_AZULEJOS: "Pisos e Azulejos",
  PINTURA: "Pintura",
} as const;

export type ConstructionStage = keyof typeof STAGE_LABELS;
