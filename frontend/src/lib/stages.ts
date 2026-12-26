/** Etapas da obra, na ordem construtiva: espelho de backend/app/services/stages.py. */
export const STAGE_LABELS = {
  CONCRETO: "Concreto e Estrutura",
  ALVENARIA: "Alvenaria",
  TELHADO: "Telhado e Cobertura",
  REVESTIMENTO_BASE: "Revestimento de Base",
  IMPERMEABILIZACAO: "Impermeabilização",
  PISOS_AZULEJOS: "Pisos e Azulejos",
  FORRO_DRYWALL: "Forro e Drywall",
  RODAPES_SOLEIRAS: "Rodapés, Soleiras e Peitoris",
  PINTURA: "Pintura",
} as const;

export type ConstructionStage = keyof typeof STAGE_LABELS;
