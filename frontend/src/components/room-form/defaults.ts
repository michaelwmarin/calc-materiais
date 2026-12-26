import type {
  ExtrasConfig,
  MasonryConfig,
  Opening,
  OpeningKind,
  PaintingConfig,
  PlasterConfig,
  TilingConfig,
} from "@/types/domain";

export const DEFAULT_MASONRY: MasonryConfig = {
  enabled: false,
  block_type: "CERAMICO_9x19x19",
  mortar_mix: "1:6",
  loss_pct: 10,
};

export const DEFAULT_PLASTER: PlasterConfig = {
  enabled: false,
  chapisco: { enabled: true, thickness_mm: 5, mix: "1:3", faces: 1 },
  reboco: { enabled: true, thickness_mm: 20, mix: "1:6", faces: 1 },
  contrapiso: { enabled: false, thickness_mm: 40, leveling_mm: 0, mix: "1:4", faces: 1, loss_pct: null },
  loss_pct: 10,
};

export const DEFAULT_TILING: TilingConfig = {
  enabled: false,
  floor_enabled: true,
  wall_enabled: false,
  wall_tile_height_m: null,
  laying_pattern: "RETO",
  loss_pct: 10,
  box_area_m2: 2.0,
  wall_box_area_m2: 2.0,
  floor_reserve_boxes: 0,
  wall_reserve_boxes: 0,
  adhesive_type: "AC-II",
  adhesive_consumption_kg_m2: 5.0,
  grout_consumption_kg_m2: 0.5,
};

export const DEFAULT_PAINTING: PaintingConfig = {
  enabled: true,
  include_walls: true,
  include_ceiling: true,
  wall_faces: 1,
  coats: 2,
  include_sealer: true,
  sealer_yield_m2_per_l: 10,
  putty_type: "MASSA_CORRIDA",
  putty_consumption_kg_m2: 1.0,
  paint_yield_m2_per_l: 10,
  loss_pct: 5,
};

export const DEFAULT_EXTRAS: ExtrasConfig = {
  openings: [],
  openings_source: "LISTA",
  finishes: {
    enabled: false,
    baseboard: {
      enabled: true,
      unit: "BARRA",
      bar_length_m: 2.4,
      height_cm: 7,
      doors_width_m: 0,
      loss_pct: 10,
    },
    threshold: { enabled: false, unit: "UN", quantity: 0, width_m: 0.8, depth_cm: 15, loss_pct: 0 },
    sill: { enabled: false, unit: "UN", side_m: 0.05, depth_cm: 15, loss_pct: 0 },
  },
};

/** Limites da API para os campos de rodapé, soleira e peitoril. */
export const FINISH_LIMITS = {
  bar_length_m: { min: 0.5, max: 12 },
  height_cm: { min: 1, max: 50 },
  doors_width_m: { min: 0, max: 100 },
  loss_pct: { min: 0, max: 50 },
  quantity: { min: 0, max: 50 },
  width_m: { min: 0.01, max: 20 },
  side_m: { min: 0, max: 0.5 },
  depth_cm: { min: 1, max: 100 },
} as const;

export const MAX_OPENINGS = 30;

export function newOpening(kind: OpeningKind): Opening {
  const size = kind === "porta" ? { width_m: 0.8, height_m: 2.1 } : { width_m: 1.2, height_m: 1.2 };
  return { kind, ...size, quantity: 1, label: "" };
}

export function openingsArea(openings: Opening[]): number {
  return openings.reduce((sum, o) => sum + o.width_m * o.height_m * o.quantity, 0);
}

export const MAX_RESERVE_BOXES = 100;

export function isValidReserve(value: number | undefined): value is number {
  return Number.isInteger(value) && value! >= 0 && value! <= MAX_RESERVE_BOXES;
}

/** Configurações salvas, completadas com o padrão do que cômodos antigos ainda não têm. */
export function fillMasonry(saved: MasonryConfig | null): MasonryConfig {
  return { ...DEFAULT_MASONRY, ...saved };
}

export function fillPlaster(saved: PlasterConfig | null): PlasterConfig {
  return {
    ...DEFAULT_PLASTER,
    ...saved,
    chapisco: { ...DEFAULT_PLASTER.chapisco, ...saved?.chapisco },
    reboco: { ...DEFAULT_PLASTER.reboco, ...saved?.reboco },
    contrapiso: { ...DEFAULT_PLASTER.contrapiso, ...saved?.contrapiso },
  };
}

export function fillTiling(saved: TilingConfig | null): TilingConfig {
  if (!saved) return DEFAULT_TILING;
  return {
    ...DEFAULT_TILING,
    ...saved,
    // Cômodos antigos usavam a mesma caixa no piso e na parede
    wall_box_area_m2: saved.wall_box_area_m2 ?? saved.box_area_m2,
  };
}

export function fillPainting(saved: PaintingConfig | null): PaintingConfig {
  return saved ? { ...DEFAULT_PAINTING, ...saved } : { ...DEFAULT_PAINTING, enabled: false };
}

/** Um valor inválido só chega aqui com o campo oculto, fora do alcance de quem edita. */
export function cleanReserves(tiling: TilingConfig): TilingConfig {
  return {
    ...tiling,
    floor_reserve_boxes: isValidReserve(tiling.floor_reserve_boxes) ? tiling.floor_reserve_boxes : 0,
    wall_reserve_boxes: isValidReserve(tiling.wall_reserve_boxes) ? tiling.wall_reserve_boxes : 0,
  };
}

export function fillExtras(saved: ExtrasConfig | null): ExtrasConfig {
  const { finishes } = DEFAULT_EXTRAS;
  return {
    ...DEFAULT_EXTRAS,
    ...saved,
    finishes: {
      ...finishes,
      ...saved?.finishes,
      baseboard: { ...finishes.baseboard, ...saved?.finishes?.baseboard },
      threshold: { ...finishes.threshold, ...saved?.finishes?.threshold },
      sill: { ...finishes.sill, ...saved?.finishes?.sill },
    },
  };
}

/** Troca pelo padrão o número fora do limite: só pode estar em um campo que ficou oculto. */
function cleanGroup<T extends object>(group: T, defaults: T): T {
  const limits: Record<string, { min: number; max: number } | undefined> = FINISH_LIMITS;
  const entries = Object.entries(group).map(([key, value]) => {
    const limit = limits[key];
    const invalid = limit && !(value >= limit.min && value <= limit.max);
    return [key, invalid ? defaults[key as keyof T] : value];
  });
  return Object.fromEntries(entries) as T;
}

/** Sem vãos nem acabamentos, a coluna continua vazia, como nos cômodos antigos. */
export function cleanExtras(extras: ExtrasConfig): ExtrasConfig | null {
  const { openings, finishes } = extras;
  if (openings.length === 0 && !finishes.enabled) return null;
  const defaults = DEFAULT_EXTRAS.finishes;
  return {
    ...extras,
    finishes: {
      ...finishes,
      baseboard: cleanGroup(finishes.baseboard, defaults.baseboard),
      threshold: cleanGroup(finishes.threshold, defaults.threshold),
      sill: cleanGroup(finishes.sill, defaults.sill),
    },
  };
}
