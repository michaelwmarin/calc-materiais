"use client";

import { useState } from "react";
import { ElementFormShell, type ElementFormProps } from "@/components/element-form/ElementFormShell";
import { RoofFields } from "@/components/element-form/RoofFields";
import { cleanGroup } from "@/components/room-form/defaults";
import { DEFAULT_ROOF, MAX_ROOF_M2, ROOF_LIMITS, ROOF_NOTE, roofGeometry, sheetFits } from "@/lib/roof";
import type { RoofConfig, RoofElement } from "@/types/domain";

export function RoofElementForm({ initialElement, onClose, onSubmit }: ElementFormProps<RoofElement>) {
  const [config, setConfig] = useState<RoofConfig>({ ...DEFAULT_ROOF, ...initialElement?.config });
  return (
    <ElementFormShell
      initialElement={initialElement}
      onClose={onClose}
      note={ROOF_NOTE}
      noun="telhado"
      placeholder="Ex.: Telhado da casa, Cobertura da garagem"
      invalid={!sheetFits(config) || roofGeometry(config).sloped > MAX_ROOF_M2}
      onSubmit={(name) =>
        onSubmit({ element_type: "TELHADO", name, config: cleanGroup(config, DEFAULT_ROOF, ROOF_LIMITS) })
      }
    >
      <RoofFields config={config} setConfig={setConfig} />
    </ElementFormShell>
  );
}
