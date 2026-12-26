import type { ProjectDetail } from "@/types/domain";

/** Ajuste temporário da lista: não é salvo e vale enquanto a página da obra está aberta. */
export interface GlobalLoss {
  enabled: boolean;
  pct: number;
}

/** O percentual global em uso, só quando ele muda a perda de algum cálculo da obra. */
export function differingGlobalLoss({ rooms, elements }: ProjectDetail, { enabled, pct }: GlobalLoss): number | null {
  if (!enabled) return null;
  const saved = rooms.flatMap(({ calculation }) => {
    const { masonry, plaster, tiling, painting, finishes, waterproofing, drywall_ceiling } = calculation;
    return [
      masonry?.loss_pct,
      ...(plaster?.layers.map((layer) => layer.loss_pct) ?? []),
      tiling?.loss_pct,
      painting?.loss_pct,
      finishes?.baseboard?.loss_pct,
      finishes?.threshold?.loss_pct,
      finishes?.sill?.loss_pct,
      waterproofing?.loss_pct,
      waterproofing?.protection?.loss_pct,
      drywall_ceiling?.loss_pct,
    ];
  });
  for (const element of elements) {
    if (element.element_type === "TELHADO") {
      saved.push(...element.calculation.materials.map((material) => material.loss_pct));
    } else {
      saved.push(element.calculation.loss_pct);
    }
  }
  return saved.some((loss) => loss !== undefined && loss !== pct) ? pct : null;
}
