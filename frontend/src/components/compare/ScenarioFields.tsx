import type { SetStateAction } from "react";
import type { PresetId, Scenario } from "@/components/compare/scenarios";
import type { FormExtras } from "@/components/room-form/defaults";
import { DrywallCeilingFields } from "@/components/room-form/DrywallCeilingFields";
import { FinishesFields } from "@/components/room-form/FinishesFields";
import { MasonryFields } from "@/components/room-form/MasonryFields";
import { PaintingFields } from "@/components/room-form/PaintingFields";
import { PlasterFields } from "@/components/room-form/PlasterFields";
import { TilingFields } from "@/components/room-form/TilingFields";
import { WaterproofingFields } from "@/components/room-form/WaterproofingFields";
import type { SurfaceType } from "@/types/domain";

interface ScenarioFieldsProps {
  preset: PresetId;
  scenario: Scenario;
  surfaceType: SurfaceType;
  onChange: (update: (scenario: Scenario) => Scenario) => void;
}

/** Os mesmos campos do formulário do cômodo; um atalho mostra só o módulo que ele compara. */
export function ScenarioFields({ preset, scenario, surfaceType, onChange }: ScenarioFieldsProps) {
  function setter<K extends keyof Scenario>(key: K) {
    return (action: SetStateAction<Scenario[K]>) =>
      onChange((prev) => ({ ...prev, [key]: typeof action === "function" ? action(prev[key]) : action }));
  }
  function extrasSetter<K extends "finishes" | "waterproofing" | "drywall_ceiling">(key: K) {
    return (action: SetStateAction<FormExtras[K]>) =>
      onChange((prev) => ({
        ...prev,
        extras: { ...prev.extras, [key]: typeof action === "function" ? action(prev.extras[key]) : action },
      }));
  }

  const masonry = <MasonryFields config={scenario.masonry} setConfig={setter("masonry")} />;
  const tiling = <TilingFields config={scenario.tiling} setConfig={setter("tiling")} />;
  const painting = (
    <PaintingFields config={scenario.painting} setConfig={setter("painting")} surfaceType={surfaceType} />
  );
  if (preset === "blocks") return masonry;
  if (preset === "tiles") return tiling;
  if (preset === "paint") return painting;

  const { finishes, waterproofing, drywall_ceiling, openings } = scenario.extras;
  return (
    <div className="space-y-4">
      {masonry}
      <PlasterFields config={scenario.plaster} setConfig={setter("plaster")} />
      {tiling}
      {painting}
      <FinishesFields
        config={finishes}
        setConfig={extrasSetter("finishes")}
        openings={openings}
        surfaceType={surfaceType}
      />
      <WaterproofingFields
        config={waterproofing}
        setConfig={extrasSetter("waterproofing")}
        openings={openings}
        surfaceType={surfaceType}
        hasScreed={scenario.plaster.enabled && scenario.plaster.contrapiso.enabled}
      />
      <DrywallCeilingFields
        config={drywall_ceiling}
        setConfig={extrasSetter("drywall_ceiling")}
        surfaceType={surfaceType}
      />
    </div>
  );
}
