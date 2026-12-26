import type { ReactNode } from "react";

/** Quatro campos por linha, dois no celular. */
export const FIELD_GRID_CLASS = "grid grid-cols-2 gap-3 sm:grid-cols-4";

interface FieldGroupProps {
  label: string;
  enabled: boolean;
  onToggle: (enabled: boolean) => void;
  children: ReactNode;
}

/** Parte opcional de um módulo: os campos só aparecem com ela marcada. */
export function FieldGroup({ label, enabled, onToggle, children }: FieldGroupProps) {
  return (
    <div className="space-y-3 rounded bg-[#F8FAFC] p-3">
      <label className="inline-flex items-center gap-2 text-xs font-semibold text-[#0F172A] cursor-pointer">
        <input
          type="checkbox"
          checked={enabled}
          onChange={(e) => onToggle(e.target.checked)}
          className="h-4 w-4 accent-[#C2410C]"
        />
        {label}
      </label>
      {enabled && children}
    </div>
  );
}

interface SelectFieldProps<T extends string> {
  id: string;
  label: string;
  value: T;
  options: Record<T, string>;
  onChange: (value: T) => void;
}

export function SelectField<T extends string>({ id, label, value, options, onChange }: SelectFieldProps<T>) {
  return (
    <div className="min-w-0 space-y-1">
      <label htmlFor={id} className="block text-xs font-medium text-[#475569]">
        {label}
      </label>
      <select
        id={id}
        value={value}
        onChange={(e) => onChange(e.target.value as T)}
        className="w-full rounded-md border border-[#CBD5E1] bg-white px-2 py-1.5 text-sm"
      >
        {(Object.entries(options) as [T, string][]).map(([option, text]) => (
          <option key={option} value={option}>
            {text}
          </option>
        ))}
      </select>
    </div>
  );
}
