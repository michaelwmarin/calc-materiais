import type { MetalModel, MetalSale, RoofBase, RoofConfig, RoofSystem, SaleUnit } from "@/types/domain";

/** O mesmo texto de ROOF_NOTE, em backend/app/services/roof.py. */
export const ROOF_NOTE =
  "Telhado: estimativa de materiais, com consumos que variam por fabricante. Não inclui tesouras, apoios, " +
  "pilares, vigas nem cálculo de flecha e vento, e não substitui o projeto estrutural ou de carpintaria.";

export const ROOF_SYSTEMS: Record<RoofSystem, string> = {
  CERAMICA: "Cerâmica",
  FIBROCIMENTO: "Fibrocimento ondulada",
  METALICA: "Metálica ou termoacústica",
};

export const ROOF_BASES: Record<RoofBase, string> = {
  PROJECAO: "Projeção retangular",
  AREA: "Área inclinada (m²)",
};

export const METAL_MODELS: Record<MetalModel, string> = {
  SIMPLES: "Metálica simples",
  TERMOACUSTICA: "Termoacústica",
};

export const METAL_SALES: Record<MetalSale, string> = {
  M2: "Por m²",
  METRO: "Por metro (largura útil)",
};

export const SALE_UNITS: Record<SaleUnit, string> = { BARRA: "Barra", METRO: "Metro" };

/** Padrões que mudam com a telha: espelho de SYSTEM_DEFAULTS no backend. */
const SYSTEM_DEFAULTS: Record<RoofSystem, Pick<RoofConfig, "slope_pct" | "loss_pct" | "purlin_spacing_m">> = {
  CERAMICA: { slope_pct: 30, loss_pct: 10, purlin_spacing_m: 1.8 },
  FIBROCIMENTO: { slope_pct: 12, loss_pct: 5, purlin_spacing_m: 1.6 },
  METALICA: { slope_pct: 8, loss_pct: 5, purlin_spacing_m: 1.6 },
};

export const DEFAULT_ROOF: RoofConfig = {
  system: "CERAMICA",
  base: "PROJECAO",
  length_m: 10,
  width_m: 6,
  eave_m: 0.5,
  waters: 2,
  area_m2: 60,
  ...SYSTEM_DEFAULTS.CERAMICA,
  tiles_un_m2: 16,
  sheet_width_m: 1.1,
  sheet_length_m: 2.44,
  side_overlap_m: 0.05,
  end_overlap_m: 0.2,
  metal_model: "SIMPLES",
  metal_sale: "M2",
  metal_width_m: 1,
  ridge_enabled: true,
  ridge_length_m: null,
  ridge_un_m: 3,
  ridge_piece_m: 1.05,
  ridge_sale: "BARRA",
  ridge_bar_m: 3,
  fixers_enabled: true,
  fixers_un_sheet: 4,
  fixers_un_m2: 4,
  battens_enabled: false,
  batten_spacing_m: 0.35,
  batten_bar_m: 3,
  rafters_enabled: false,
  rafter_spacing_m: 0.5,
  rafter_bar_m: 4,
  purlins_enabled: false,
  purlin_bar_m: 4,
  wood_loss_pct: null,
  gutter_enabled: false,
  gutter_length_m: 0,
  flashing_enabled: false,
  flashing_length_m: 0,
  trim_sale: "BARRA",
  trim_bar_m: 3,
  trim_loss_pct: null,
};

const SIDE = { min: 0.1, max: 500 };
const SPACING = { min: 0.05, max: 10 };
const BAR = { min: 0.5, max: 12 };
const LOSS = { min: 0, max: 50 };
const RUN = { min: 0, max: 2000 };

/** Limites da API para os campos do telhado. */
export const ROOF_LIMITS = {
  length_m: SIDE,
  width_m: SIDE,
  eave_m: { min: 0, max: 5 },
  slope_pct: { min: 0, max: 200 },
  area_m2: { min: 0.1, max: 20000 },
  loss_pct: LOSS,
  tiles_un_m2: { min: 1, max: 100 },
  sheet_width_m: { min: 0.2, max: 3 },
  sheet_length_m: { min: 0.3, max: 12 },
  side_overlap_m: { min: 0, max: 2 },
  end_overlap_m: { min: 0, max: 2 },
  metal_width_m: { min: 0.2, max: 3 },
  ridge_length_m: { min: 0.01, max: 2000 },
  ridge_un_m: { min: 0.1, max: 20 },
  ridge_piece_m: { min: 0.1, max: 12 },
  ridge_bar_m: BAR,
  fixers_un_sheet: { min: 0.1, max: 50 },
  fixers_un_m2: { min: 0.1, max: 50 },
  batten_spacing_m: SPACING,
  batten_bar_m: BAR,
  rafter_spacing_m: SPACING,
  rafter_bar_m: BAR,
  purlin_spacing_m: SPACING,
  purlin_bar_m: BAR,
  wood_loss_pct: LOSS,
  gutter_length_m: RUN,
  flashing_length_m: RUN,
  trim_bar_m: BAR,
  trim_loss_pct: LOSS,
} as const;

export const MAX_ROOF_M2 = 20000;

/** Troca a telha e os padrões dela, sem mexer nos valores que a pessoa já alterou. */
export function changeSystem(config: RoofConfig, system: RoofSystem): RoofConfig {
  const [before, after] = [SYSTEM_DEFAULTS[config.system], SYSTEM_DEFAULTS[system]];
  const keep = (key: keyof typeof before) => (config[key] === before[key] ? after[key] : config[key]);
  return {
    ...config,
    system,
    slope_pct: keep("slope_pct"),
    loss_pct: keep("loss_pct"),
    purlin_spacing_m: keep("purlin_spacing_m"),
  };
}

export interface RoofGeometry {
  /** Com o beiral; null quando a área inclinada é informada. */
  projected: number | null;
  factor: number | null;
  sloped: number;
  /** Cumeeira, e espigões em 4 águas; 0 quando não há o que sugerir. */
  suggestedRidge: number;
  /** Beirais que recebem água: um lado maior por água, ou o contorno em 4 águas. */
  suggestedGutter: number;
}

/** Espelho das propriedades de RoofConfig no backend, para a prévia. */
export function roofGeometry(config: RoofConfig): RoofGeometry {
  if (config.base === "AREA") {
    return { projected: null, factor: null, sloped: config.area_m2, suggestedRidge: 0, suggestedGutter: 0 };
  }
  const slope = config.slope_pct / 100;
  const length = config.length_m + 2 * config.eave_m;
  const width = config.width_m + 2 * config.eave_m;
  const [longest, shortest] = [Math.max(length, width), Math.min(length, width)];
  const factor = Math.sqrt(1 + slope ** 2);
  const hips = longest - shortest + 2 * shortest * Math.sqrt(2 + slope ** 2);
  return {
    projected: length * width,
    factor,
    sloped: length * width * factor,
    suggestedRidge: { 1: 0, 2: longest, 4: hips }[config.waters],
    suggestedGutter: config.waters === 4 ? 2 * (length + width) : config.waters * longest,
  };
}

/** Mesma regra do backend: ao menos 10 cm úteis em cada lado da chapa. */
export function sheetFits(config: RoofConfig): boolean {
  const { sheet_width_m, sheet_length_m, side_overlap_m, end_overlap_m } = config;
  return (
    config.system !== "FIBROCIMENTO" ||
    Math.min(sheet_width_m - side_overlap_m, sheet_length_m - end_overlap_m) >= 0.1
  );
}
