import type { ConcreteConfig, ConcreteMix, ConcretePurpose, ConcreteShape, ConcreteSupply } from "@/types/domain";

/** O mesmo texto de STRUCTURAL_NOTE, em backend/app/services/concrete.py. */
export const STRUCTURAL_NOTE =
  "Concreto: estimativa somente do concreto, sem aço nem armadura. Não substitui o projeto estrutural.";

export const CONCRETE_SHAPES: Record<ConcreteShape, string> = {
  SAPATA: "Sapata, bloco ou base",
  PILAR: "Pilar",
  VIGA: "Viga ou baldrame",
  LAJE: "Laje maciça, radier ou lastro",
  VOLUME: "Volume direto",
};

export const CONCRETE_PURPOSES: Record<ConcretePurpose, string> = {
  VERGA: "Verga ou contraverga",
  CALCADA: "Calçada ou piso externo",
};

/** Os mesmos formatos de _PURPOSE_SHAPES, em backend/app/schemas/element.py. */
const PURPOSES_BY_SHAPE: Record<ConcreteShape, ConcretePurpose[]> = {
  SAPATA: [],
  PILAR: [],
  VIGA: ["VERGA"],
  LAJE: ["CALCADA"],
  VOLUME: ["VERGA", "CALCADA"],
};

export const purposesOf = (shape: ConcreteShape): ConcretePurpose[] => PURPOSES_BY_SHAPE[shape];

export const CONCRETE_SUPPLIES: Record<ConcreteSupply, string> = {
  OBRA: "Virado em obra",
  USINADO: "Usinado",
};

export const CONCRETE_MIXES: Record<ConcreteMix, string> = {
  "1:2:3": "1:2:3 (350 kg/m³)",
  "1:2,5:3,5": "1:2,5:3,5 (295 kg/m³)",
  "1:3:4": "1:3:4 (255 kg/m³)",
  CUSTOM: "Consumos próprios",
};

export const DEFAULT_CONCRETE: ConcreteConfig = {
  shape: "SAPATA",
  purpose: null,
  quantity: 1,
  length_m: 0.8,
  width_m: 0.8,
  height_m: 0.3,
  area_m2: null,
  thickness_mm: 100,
  volume_m3: 1,
  supply: "OBRA",
  mix: "1:2:3",
  cement_kg_m3: 350,
  sand_m3_m3: 0.49,
  gravel_m3_m3: 0.74,
  sand_bulking_pct: 0,
  loss_pct: 5,
};

/** Limites da API para os campos do concreto. */
export const CONCRETE_LIMITS = {
  quantity: { min: 1, max: 1000 },
  length_m: { min: 0.01, max: 500 },
  width_m: { min: 0.01, max: 500 },
  height_m: { min: 0.01, max: 500 },
  area_m2: { min: 0.01, max: 10000 },
  thickness_mm: { min: 10, max: 2000 },
  volume_m3: { min: 0.01, max: 10000 },
  cement_kg_m3: { min: 50, max: 800 },
  sand_m3_m3: { min: 0, max: 2 },
  gravel_m3_m3: { min: 0, max: 2 },
  sand_bulking_pct: { min: 0, max: 40 },
  loss_pct: { min: 0, max: 50 },
} as const;

export const MAX_CONCRETE_M3 = 10000;

type Measures = Pick<ConcreteConfig, "length_m" | "width_m" | "height_m">;

const STARTING_MEASURES: Partial<Record<ConcreteShape, Measures>> = {
  SAPATA: { length_m: 0.8, width_m: 0.8, height_m: 0.3 },
  PILAR: { length_m: 0.2, width_m: 0.2, height_m: 2.8 },
  VIGA: { length_m: 5, width_m: 0.15, height_m: 0.3 },
  LAJE: { length_m: 4, width_m: 3, height_m: 0.3 },
};

/** Troca o formato e as medidas iniciais dele, sem mexer nas que a pessoa já alterou. A identificação que não serve sai. */
export function changeShape(config: ConcreteConfig, shape: ConcreteShape): ConcreteConfig {
  const before = STARTING_MEASURES[config.shape];
  const untouched =
    before &&
    config.length_m === before.length_m &&
    config.width_m === before.width_m &&
    config.height_m === before.height_m;
  const purpose = config.purpose && purposesOf(shape).includes(config.purpose) ? config.purpose : null;
  return { ...config, ...(untouched ? STARTING_MEASURES[shape] : {}), shape, purpose };
}

/** Volume de todas as peças, sem a perda: espelho de ConcreteConfig.unit_volume_m3 no backend. */
export function concreteVolume(config: ConcreteConfig): number {
  const { shape, quantity, length_m, width_m, height_m, area_m2, thickness_mm, volume_m3 } = config;
  if (shape === "VOLUME") return quantity * volume_m3;
  if (shape === "LAJE") return (quantity * (area_m2 ?? length_m * width_m) * thickness_mm) / 1000;
  return quantity * length_m * width_m * height_m;
}
