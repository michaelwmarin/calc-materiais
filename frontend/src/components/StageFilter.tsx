import { STAGE_LABELS } from "@/lib/format";
import type { ConstructionStage, ShoppingListStage } from "@/types/domain";

interface StageFilterProps {
  /** Etapas presentes na obra, na ordem construtiva. */
  stages: ShoppingListStage[];
  value: ConstructionStage | null;
  onChange: (stage: ConstructionStage | null) => void;
}

export function StageFilter({ stages, value, onChange }: StageFilterProps) {
  const total = stages.reduce((sum, { item_count }) => sum + item_count, 0);
  const options = [
    { stage: null, label: "Todas", count: total },
    ...stages.map(({ stage, item_count }) => ({ stage, label: STAGE_LABELS[stage], count: item_count })),
  ];
  return (
    <div role="group" aria-label="Filtrar por etapa da obra" className="flex flex-wrap items-center gap-2">
      <span className="w-full text-sm font-semibold text-[#0F172A] md:mr-1 md:w-auto">Etapa:</span>
      {options.map(({ stage, label, count }) => {
        const active = stage === value;
        return (
          <button
            key={label}
            type="button"
            aria-pressed={active}
            onClick={() => onChange(stage)}
            className={`min-h-10 rounded-full border px-3.5 text-sm font-semibold cursor-pointer ${
              active
                ? "border-[#C2410C] bg-[#C2410C] text-white"
                : "border-[#CBD5E1] bg-white text-[#475569] hover:bg-[#F1F5F9]"
            }`}
          >
            {label} <span className="font-medium">({count})</span>
          </button>
        );
      })}
    </div>
  );
}
