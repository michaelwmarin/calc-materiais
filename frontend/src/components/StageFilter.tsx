import { STAGE_LABELS } from "@/lib/stages";
import type { ConstructionStage } from "@/types/domain";

interface FilterChipsProps<T extends string> {
  title: string;
  /** Nome do grupo para leitores de tela. */
  groupLabel: string;
  options: { value: T | null; label: string; count: number }[];
  value: T | null;
  onChange: (value: T | null) => void;
}

export function FilterChips<T extends string>({
  title,
  groupLabel,
  options,
  value,
  onChange,
}: FilterChipsProps<T>) {
  return (
    <div role="group" aria-label={groupLabel} className="flex flex-wrap items-center gap-2">
      <span className="w-full text-sm font-semibold text-[#0F172A] md:mr-1 md:w-auto">{title}</span>
      {options.map((option) => {
        const active = option.value === value;
        return (
          <button
            key={option.label}
            type="button"
            aria-pressed={active}
            onClick={() => onChange(option.value)}
            className={`min-h-10 rounded-full border px-3.5 text-sm font-semibold cursor-pointer ${
              active
                ? "border-[#C2410C] bg-[#C2410C] text-white"
                : "border-[#CBD5E1] bg-white text-[#475569] hover:bg-[#F1F5F9]"
            }`}
          >
            {option.label} <span className="font-medium">({option.count})</span>
          </button>
        );
      })}
    </div>
  );
}

interface StageFilterProps {
  /** Etapas presentes na obra, na ordem construtiva. */
  stages: { stage: ConstructionStage; item_count: number }[];
  value: ConstructionStage | null;
  onChange: (stage: ConstructionStage | null) => void;
}

export function StageFilter({ stages, value, onChange }: StageFilterProps) {
  const total = stages.reduce((sum, { item_count }) => sum + item_count, 0);
  return (
    <FilterChips
      title="Etapa:"
      groupLabel="Filtrar por etapa da obra"
      options={[
        { value: null, label: "Todas", count: total },
        ...stages.map(({ stage, item_count }) => ({
          value: stage,
          label: STAGE_LABELS[stage],
          count: item_count,
        })),
      ]}
      value={value}
      onChange={onChange}
    />
  );
}
