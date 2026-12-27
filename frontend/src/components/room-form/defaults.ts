import { doorFields, openingPosition } from "@/lib/floorPlan";
import type {
  DrywallCeilingConfig,
  DrywallWallConfig,
  ExtrasConfig,
  MasonryConfig,
  Opening,
  OpeningKind,
  PaintingConfig,
  PlasterConfig,
  SurfaceType,
  TilingConfig,
  WaterproofingConfig,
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

export const DEFAULT_WATERPROOFING: WaterproofingConfig = {
  enabled: false,
  system: "ARGAMASSA_POLIMERICA",
  upturn_enabled: true,
  upturn_height_m: 0.3,
  doors_width_m: 0,
  extra_area_m2: 0,
  reinforcement_enabled: false,
  reinforcement_width_m: 0.2,
  reinforcement_extra_m2: 0,
  reinforcement_roll_m2: 50,
  reinforcement_loss_pct: 10,
  polymer: { consumption_kg_m2: 3, package_kg: 18, loss_pct: 10 },
  acrylic: { consumption_kg_m2: 1.3, package_kg: 18, loss_pct: 10 },
  sheet: { roll_area_m2: 10, overlap_pct: 10, loss_pct: 0, primer: true, primer_l_m2: 0.35 },
  protection: { enabled: false, thickness_mm: 30, mix: "1:3", loss_pct: 10 },
};

export const DEFAULT_DRYWALL_CEILING: DrywallCeilingConfig = {
  enabled: false,
  board_type: "ST",
  board_size: "120x180",
  perimeter_profile: "TABICA",
  perimeter_bar_m: 3,
  loss_pct: 10,
  f530_m_m2: 1.7,
  f530_bar_m: 3,
  hangers_un_m2: 1.5,
  screws_un_m2: 14,
  finishing: true,
  tape_m_m2: 1.5,
  tape_roll_m: 50,
  compound_kg_m2: 0.45,
  compound_pail_kg: 15,
  joiners_enabled: false,
  joiners_un_bar: 1,
  metal_screws_enabled: false,
  metal_screws_un_m2: 2,
  anchors_enabled: false,
  anchors_un_hanger: 1,
  insulation_enabled: false,
  insulation_type: "VIDRO",
  insulation_roll_m2: 15,
};

export const DEFAULT_DRYWALL_WALL: DrywallWallConfig = {
  enabled: false,
  source: "SUPERFICIE",
  manual_length_m: 3,
  manual_height_m: 2.7,
  manual_openings_m2: 0,
  board_type: "ST",
  board_size: "120x240",
  boards_per_face: 1,
  stud_spacing_cm: 60,
  profile_mm: "48",
  profile_bar_m: 3,
  loss_pct: 10,
  screws_un_m: 7.5,
  metal_screws_un_m2: 2,
  finishing: true,
  tape_type: "PAPEL",
  tape_m_m2: 1.5,
  tape_roll_m: 50,
  compound_kg_m2: 0.45,
  compound_pail_kg: 15,
  insulation_enabled: false,
  insulation_type: "VIDRO",
  insulation_roll_m2: 15,
};

/** Extras no formulário, onde impermeabilização, forro e parede estão sempre preenchidos, ligados ou não. */
export interface FormExtras extends ExtrasConfig {
  waterproofing: WaterproofingConfig;
  drywall_ceiling: DrywallCeilingConfig;
  drywall_wall: DrywallWallConfig;
}

export const DEFAULT_EXTRAS: FormExtras = {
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
  waterproofing: DEFAULT_WATERPROOFING,
  drywall_ceiling: DEFAULT_DRYWALL_CEILING,
  drywall_wall: DEFAULT_DRYWALL_WALL,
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

/** Limites da API para os campos de impermeabilização. */
export const WATERPROOFING_LIMITS = {
  upturn_height_m: { min: 0.05, max: 2 },
  doors_width_m: { min: 0, max: 100 },
  extra_area_m2: { min: 0, max: 500 },
  reinforcement_width_m: { min: 0.05, max: 2 },
  reinforcement_extra_m2: { min: 0, max: 500 },
  reinforcement_roll_m2: { min: 1, max: 500 },
  reinforcement_loss_pct: { min: 0, max: 50 },
  consumption_kg_m2: { min: 0.1, max: 20 },
  package_kg: { min: 0.5, max: 50 },
  loss_pct: { min: 0, max: 50 },
  roll_area_m2: { min: 1, max: 50 },
  overlap_pct: { min: 0, max: 50 },
  primer_l_m2: { min: 0.05, max: 2 },
  thickness_mm: { min: 5, max: 150 },
} as const;

/** Limites da API para os campos do forro de drywall. */
export const DRYWALL_LIMITS = {
  perimeter_bar_m: { min: 0.5, max: 12 },
  loss_pct: { min: 0, max: 50 },
  f530_m_m2: { min: 0.1, max: 20 },
  f530_bar_m: { min: 0.5, max: 12 },
  hangers_un_m2: { min: 0.1, max: 20 },
  screws_un_m2: { min: 1, max: 100 },
  tape_m_m2: { min: 0.1, max: 20 },
  tape_roll_m: { min: 5, max: 500 },
  compound_kg_m2: { min: 0.05, max: 5 },
  compound_pail_kg: { min: 0.5, max: 50 },
  joiners_un_bar: { min: 0.1, max: 10 },
  metal_screws_un_m2: { min: 0.1, max: 20 },
  anchors_un_hanger: { min: 1, max: 10 },
  insulation_roll_m2: { min: 1, max: 100 },
} as const;

/** Limites da API para os campos da parede de drywall. */
export const DRYWALL_WALL_LIMITS = {
  manual_length_m: { min: 0.1, max: 500 },
  manual_height_m: { min: 0.1, max: 30 },
  manual_openings_m2: { min: 0, max: 1000 },
  stud_spacing_cm: { min: 20, max: 60 },
  profile_bar_m: { min: 0.5, max: 12 },
  loss_pct: { min: 0, max: 50 },
  screws_un_m: { min: 1, max: 50 },
  metal_screws_un_m2: { min: 0.1, max: 20 },
  tape_m_m2: { min: 0.1, max: 20 },
  tape_roll_m: { min: 5, max: 500 },
  compound_kg_m2: { min: 0.05, max: 5 },
  compound_pail_kg: { min: 0.5, max: 50 },
  insulation_roll_m2: { min: 1, max: 100 },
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

export function fillExtras(saved: ExtrasConfig | null): FormExtras {
  const { finishes, waterproofing } = DEFAULT_EXTRAS;
  const proofing = saved?.waterproofing;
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
    waterproofing: {
      ...waterproofing,
      ...proofing,
      polymer: { ...waterproofing.polymer, ...proofing?.polymer },
      acrylic: { ...waterproofing.acrylic, ...proofing?.acrylic },
      sheet: { ...waterproofing.sheet, ...proofing?.sheet },
      protection: { ...waterproofing.protection, ...proofing?.protection },
    },
    drywall_ceiling: { ...DEFAULT_DRYWALL_CEILING, ...saved?.drywall_ceiling },
    drywall_wall: { ...DEFAULT_DRYWALL_WALL, ...saved?.drywall_wall },
  };
}

type Limits = Readonly<Record<string, { min: number; max: number } | undefined>>;

/** Troca pelo padrão o número fora do limite: só pode estar em um campo que ficou oculto. */
export function cleanGroup<T extends object>(group: T, defaults: T, limits: Limits = FINISH_LIMITS): T {
  const entries = Object.entries(group).map(([key, value]) => {
    const limit = limits[key];
    const invalid = limit && !(value >= limit.min && value <= limit.max);
    return [key, invalid ? defaults[key as keyof T] : value];
  });
  return Object.fromEntries(entries) as T;
}

function cleanWaterproofing(config: WaterproofingConfig): WaterproofingConfig | null {
  if (!config.enabled) return null;
  const defaults = DEFAULT_WATERPROOFING;
  const clean = <T extends object>(group: T, original: T) => cleanGroup(group, original, WATERPROOFING_LIMITS);
  return {
    ...clean(config, defaults),
    polymer: clean(config.polymer, defaults.polymer),
    acrylic: clean(config.acrylic, defaults.acrylic),
    sheet: clean(config.sheet, defaults.sheet),
    protection: clean(config.protection, defaults.protection),
  };
}

/** Sem vãos e com os módulos desligados, a coluna continua vazia, como nos cômodos antigos. */
export function cleanExtras(extras: FormExtras, surfaceType: SurfaceType): ExtrasConfig | null {
  const { finishes } = extras;
  // A posição e a abertura que não valem para a superfície, a quantidade ou o tipo não são gravadas
  const openings = extras.openings.map((o) => ({ ...o, ...openingPosition(o, surfaceType), ...doorFields(o, surfaceType) }));
  const waterproofing = cleanWaterproofing(extras.waterproofing);
  const drywall_ceiling = extras.drywall_ceiling.enabled
    ? cleanGroup(extras.drywall_ceiling, DEFAULT_DRYWALL_CEILING, DRYWALL_LIMITS)
    : null;
  const drywall_wall = extras.drywall_wall.enabled
    ? cleanGroup(extras.drywall_wall, DEFAULT_DRYWALL_WALL, DRYWALL_WALL_LIMITS)
    : null;
  if (openings.length === 0 && !finishes.enabled && !waterproofing && !drywall_ceiling && !drywall_wall) return null;
  const defaults = DEFAULT_EXTRAS.finishes;
  return {
    ...extras,
    openings,
    finishes: {
      ...finishes,
      baseboard: cleanGroup(finishes.baseboard, defaults.baseboard),
      threshold: cleanGroup(finishes.threshold, defaults.threshold),
      sill: cleanGroup(finishes.sill, defaults.sill),
    },
    waterproofing,
    drywall_ceiling,
    drywall_wall,
  };
}
