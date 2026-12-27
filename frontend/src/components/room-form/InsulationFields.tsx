import { DRYWALL_LIMITS } from "@/components/room-form/defaults";
import { FIELD_GRID_CLASS, FieldGroup, SelectField } from "@/components/room-form/FieldGroup";
import { NumberField } from "@/components/room-form/NumberField";
import { INSULATION_TYPES } from "@/lib/drywall";
import type { InsulationConfig } from "@/types/domain";

interface InsulationFieldsProps {
  idPrefix: string;
  config: InsulationConfig;
  onChange: (changes: Partial<InsulationConfig>) => void;
}

/** Lã termoacústica do forro ou da parede de drywall. */
export function InsulationFields({ idPrefix, config, onChange }: InsulationFieldsProps) {
  return (
    <FieldGroup
      label="Lã termoacústica"
      enabled={config.insulation_enabled}
      onToggle={(insulation_enabled) => onChange({ insulation_enabled })}
    >
      <div className={FIELD_GRID_CLASS}>
        <SelectField
          id={`${idPrefix}-insulation-type`}
          label="Tipo"
          value={config.insulation_type}
          options={INSULATION_TYPES}
          onChange={(insulation_type) => onChange({ insulation_type })}
        />
        <NumberField
          id={`${idPrefix}-insulation-roll-m2`}
          label="Rolo (m²)"
          value={config.insulation_roll_m2}
          {...DRYWALL_LIMITS.insulation_roll_m2}
          onChange={(insulation_roll_m2) => onChange({ insulation_roll_m2 })}
        />
      </div>
    </FieldGroup>
  );
}
