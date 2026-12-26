import type { MasonryConfig, PaintingConfig, PlasterConfig, TilingConfig } from "@/types/domain";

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
