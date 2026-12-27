import {
  cleanExtras,
  cleanReserves,
  fillExtras,
  fillMasonry,
  fillPainting,
  fillPlaster,
  fillTiling,
  type FormExtras,
} from "@/components/room-form/defaults";
import { formatNumber } from "@/lib/format";
import type {
  BlockType,
  DrywallWallConfig,
  MasonryConfig,
  PaintingConfig,
  PlasterConfig,
  RoomPayload,
  SurfaceType,
  TilingConfig,
} from "@/types/domain";

/** Os módulos de um cenário. As medidas do cômodo ficam fora, porque valem para os dois. */
export interface Scenario {
  masonry: MasonryConfig;
  plaster: PlasterConfig;
  tiling: TilingConfig;
  painting: PaintingConfig;
  extras: FormExtras;
}

export interface Measures {
  widthM: number;
  lengthM: number;
  heightM: number;
}

export type PresetId = "blocks" | "drywall" | "drywall_spacing" | "paint" | "tiles" | "custom";

export const PRESETS: { id: PresetId; label: string; hint: string }[] = [
  {
    id: "blocks",
    label: "Alvenaria (blocos)",
    hint: "Bloco cerâmico × bloco de concreto, os dois de 14 cm. Só a alvenaria, sem revestimento.",
  },
  {
    id: "drywall",
    label: "Alvenaria × drywall",
    hint: "Bloco com chapisco e reboco nos dois lados × parede de drywall com as juntas tratadas, nas mesmas paredes. A fixação das guias e os reforços do drywall não entram.",
  },
  {
    id: "drywall_spacing",
    label: "Drywall (60 × 40 cm)",
    hint: "A mesma parede com montantes a cada 60 cm × 40 cm. Para comparar 1 × 2 chapas por face, ou com e sem lã, mude os campos de cada cenário.",
  },
  {
    id: "paint",
    label: "Pintura (rendimento e demãos)",
    hint: "Menor rendimento com mais demãos × maior rendimento com menos demãos. São valores de referência: o rendimento real varia por fabricante, confira na embalagem.",
  },
  {
    id: "tiles",
    label: "Piso (reta × diagonal)",
    hint: "Paginação reta, com 10% de perda, × diagonal, com 15%. São as perdas usuais do sistema, e você pode mudar.",
  },
  {
    id: "custom",
    label: "Personalizado (A × B)",
    hint: "Os dois cenários começam iguais ao cômodo. Mude o que quiser em cada um, inclusive a parede e o forro de drywall.",
  },
];

const BLOCK_NAMES: Record<BlockType, string> = {
  CERAMICO_9x19x19: "Cerâmico 9x19x19",
  CERAMICO_14x19x19: "Cerâmico 14x19x19",
  CONCRETO_14x19x39: "Concreto 14x19x39",
  TIJOLO_MACICO: "Tijolo maciço",
};

/** O piso não existe em um muro. */
export function presetApplies(preset: PresetId, surfaceType: SurfaceType): boolean {
  return preset !== "tiles" || surfaceType === "AMBIENTE";
}

function fromRoom(room: RoomPayload): Scenario {
  return {
    masonry: fillMasonry(room.masonry_config),
    plaster: fillPlaster(room.plaster_config),
    tiling: fillTiling(room.tiling_config),
    painting: fillPainting(room.painting_config),
    extras: fillExtras(room.extras_config),
  };
}

/** O cômodo com os módulos desligados: o atalho compara um só assunto por vez. */
function allOff({ masonry, plaster, tiling, painting, extras }: Scenario): Scenario {
  return {
    masonry: { ...masonry, enabled: false },
    plaster: { ...plaster, enabled: false },
    tiling: { ...tiling, enabled: false },
    painting: { ...painting, enabled: false },
    extras: {
      ...extras,
      finishes: { ...extras.finishes, enabled: false },
      waterproofing: { ...extras.waterproofing, enabled: false },
      drywall_ceiling: { ...extras.drywall_ceiling, enabled: false },
      drywall_wall: { ...extras.drywall_wall, enabled: false },
    },
  };
}

export function buildScenarios(preset: PresetId, room: RoomPayload): { a: Scenario; b: Scenario } {
  const saved = fromRoom(room);
  const off = allOff(saved);
  const blocks = (block_type: BlockType): Scenario => ({
    ...off,
    masonry: { ...saved.masonry, enabled: true, block_type },
  });
  const paint = (paint_yield_m2_per_l: number, coats: number): Scenario => ({
    ...off,
    painting: { ...saved.painting, enabled: true, paint_yield_m2_per_l, coats },
  });
  const tiles = (laying_pattern: TilingConfig["laying_pattern"], loss_pct: number): Scenario => ({
    ...off,
    tiling: { ...saved.tiling, enabled: true, floor_enabled: true, laying_pattern, loss_pct },
  });
  const drywall = (changes: Partial<DrywallWallConfig>): Scenario => ({
    ...off,
    extras: { ...off.extras, drywall_wall: { ...saved.extras.drywall_wall, ...changes, enabled: true } },
  });
  switch (preset) {
    case "drywall":
      return {
        a: {
          ...off,
          masonry: { ...saved.masonry, enabled: true },
          plaster: {
            ...saved.plaster,
            enabled: true,
            chapisco: { ...saved.plaster.chapisco, enabled: true, faces: 2 },
            reboco: { ...saved.plaster.reboco, enabled: true, faces: 2 },
            contrapiso: { ...saved.plaster.contrapiso, enabled: false },
          },
        },
        // As mesmas paredes da alvenaria, mesmo que o cômodo só use drywall em um trecho
        b: drywall({ source: "SUPERFICIE" }),
      };
    case "drywall_spacing":
      return { a: drywall({ stud_spacing_cm: 60 }), b: drywall({ stud_spacing_cm: 40 }) };
    case "blocks":
      return { a: blocks("CERAMICO_14x19x19"), b: blocks("CONCRETO_14x19x39") };
    case "paint":
      return { a: paint(8, 3), b: paint(12, 2) };
    case "tiles":
      return { a: tiles("RETO", 10), b: tiles("DIAGONAL", 15) };
    case "custom":
      return { a: saved, b: saved };
  }
}

/** Resumo do que está sendo comparado, tirado dos campos e não do atalho, que pode ter sido editado. */
export function describeScenario(preset: PresetId, { masonry, painting, tiling, extras }: Scenario): string {
  const { enabled, stud_spacing_cm, boards_per_face, insulation_enabled } = extras.drywall_wall;
  const drywall = enabled
    ? `Drywall ${formatNumber(stud_spacing_cm)} cm · ${boards_per_face} ${boards_per_face === 1 ? "chapa" : "chapas"} por face${insulation_enabled ? " · com lã" : ""}`
    : null;
  switch (preset) {
    case "drywall":
      return [masonry.enabled && BLOCK_NAMES[masonry.block_type], drywall].filter(Boolean).join(" + ") || "Sem parede";
    case "drywall_spacing":
      return drywall ?? "Sem parede";
    case "blocks":
      return masonry.enabled ? BLOCK_NAMES[masonry.block_type] : "Sem alvenaria";
    case "paint":
      return painting.enabled
        ? `${formatNumber(painting.paint_yield_m2_per_l)} m²/L · ${painting.coats} ${painting.coats === 1 ? "demão" : "demãos"}`
        : "Sem pintura";
    case "tiles":
      return tiling.enabled
        ? `${tiling.laying_pattern === "DIAGONAL" ? "Diagonal" : "Reta"} · perda ${formatNumber(tiling.loss_pct ?? 0)}%`
        : "Sem piso";
    case "custom":
      return "";
  }
}

export function scenarioPayload(room: RoomPayload, measures: Measures, scenario: Scenario): RoomPayload {
  const extras = cleanExtras(scenario.extras, room.surface_type);
  return {
    name: room.name,
    surface_type: room.surface_type,
    width_m: room.surface_type === "MURO" ? room.width_m : measures.widthM,
    length_m: measures.lengthM,
    ceiling_height_m: measures.heightM,
    openings_area_m2: room.openings_area_m2,
    masonry_config: scenario.masonry,
    plaster_config: scenario.plaster,
    tiling_config: cleanReserves(scenario.tiling),
    painting_config: scenario.painting,
    // A posição do vão não entra na conta, e não caberia em uma parede encurtada só para comparar
    extras_config: extras && {
      ...extras,
      openings: extras.openings.map((o) => ({ ...o, wall: null, offset_m: null })),
    },
  };
}
