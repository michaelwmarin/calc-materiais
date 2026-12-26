"use client";

import { useState } from "react";
import { ConcreteFields } from "@/components/element-form/ConcreteFields";
import { ElementFormShell, type ElementFormProps } from "@/components/element-form/ElementFormShell";
import { cleanGroup } from "@/components/room-form/defaults";
import {
  CONCRETE_LIMITS,
  concreteVolume,
  DEFAULT_CONCRETE,
  MAX_CONCRETE_M3,
  STRUCTURAL_NOTE,
} from "@/lib/concrete";
import type { ConcreteConfig, ConcreteElement } from "@/types/domain";

/** Uma área inválida em campo oculto volta a "comprimento × largura"; os demais, ao padrão. */
function cleanConcrete(config: ConcreteConfig): ConcreteConfig {
  const { area_m2, ...rest } = config;
  const { min, max } = CONCRETE_LIMITS.area_m2;
  const area = area_m2 !== null && area_m2 >= min && area_m2 <= max ? area_m2 : null;
  return { ...cleanGroup(rest, DEFAULT_CONCRETE, CONCRETE_LIMITS), area_m2: area };
}

export function ConcreteElementForm({ initialElement, onClose, onSubmit }: ElementFormProps<ConcreteElement>) {
  const [config, setConfig] = useState<ConcreteConfig>({ ...DEFAULT_CONCRETE, ...initialElement?.config });
  return (
    <ElementFormShell
      initialElement={initialElement}
      onClose={onClose}
      note={STRUCTURAL_NOTE}
      noun="elemento"
      placeholder="Ex.: Viga baldrame, Sapatas, Laje da garagem"
      invalid={concreteVolume(config) > MAX_CONCRETE_M3}
      onSubmit={(name) => onSubmit({ element_type: "CONCRETO", name, config: cleanConcrete(config) })}
    >
      <ConcreteFields config={config} setConfig={setConfig} />
    </ElementFormShell>
  );
}
