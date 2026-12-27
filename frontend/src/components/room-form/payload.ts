import type { Scenario } from "@/components/compare/scenarios";
import { cleanExtras, cleanReserves } from "@/components/room-form/defaults";
import type { RoomGeometry } from "@/components/room-form/GeometryFields";
import { positionProblem, type PlanInput } from "@/lib/floorPlan";
import type { ExtrasConfig, RoomPayload, TilingConfig } from "@/types/domain";

/** O que a prévia 2D precisa, já em números. */
export function planInputOf(
  { surfaceType, widthM, lengthM, heightM, openingsM2 }: RoomGeometry,
  openings: ExtrasConfig["openings"],
  openingsSource: ExtrasConfig["openings_source"],
  tiling: TilingConfig,
): PlanInput {
  return {
    surfaceType,
    widthM: Number(widthM),
    lengthM: Number(lengthM),
    heightM: Number(heightM),
    openings,
    openingsSource,
    manualAreaM2: Number(openingsM2),
    tilePattern: tiling.enabled && tiling.floor_enabled ? tiling.laying_pattern : null,
  };
}

/** O primeiro vão que não cabe na parede escolhida, ou nada. */
export function openingsProblem({ openings, surfaceType, widthM, lengthM }: PlanInput): string | undefined {
  return openings.map((o, index) => positionProblem(o, index, surfaceType, widthM, lengthM)).find(Boolean) ?? undefined;
}

/** O formulário como a API recebe, para salvar na obra ou só calcular. */
export function buildRoomPayload(geometry: RoomGeometry, modules: Scenario): RoomPayload {
  const { name, surfaceType, widthM, lengthM, heightM, openingsM2 } = geometry;
  return {
    name: name.trim(),
    surface_type: surfaceType,
    width_m: surfaceType === "MURO" ? Number(widthM) || 0.14 : Number(widthM) || 0,
    length_m: Math.max(0.1, Number(lengthM) || 1),
    ceiling_height_m: Math.max(0.1, Number(heightM) || 2.7),
    openings_area_m2: Math.max(0, Number(openingsM2) || 0),
    masonry_config: modules.masonry,
    plaster_config: modules.plaster,
    tiling_config: cleanReserves(modules.tiling),
    painting_config: modules.painting,
    extras_config: cleanExtras(modules.extras, surfaceType),
  };
}
