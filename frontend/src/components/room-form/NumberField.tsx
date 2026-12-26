import { useState } from "react";

interface NumberFieldProps {
  id: string;
  label: string;
  value: number;
  min: number;
  max: number;
  step?: string;
  onChange: (value: number) => void;
  describedBy?: string;
}

/** Campo numérico obrigatório: guarda o texto digitado, para "0," ou um campo apagado não virarem outro valor. */
export function NumberField({
  id,
  label,
  value,
  min,
  max,
  step = "0.01",
  onChange,
  describedBy,
}: NumberFieldProps) {
  const [text, setText] = useState(String(value));
  // O valor também muda por fora, ao abrir outro cômodo ou remover uma linha
  const shown = Number(text) === value ? text : String(value);
  return (
    <div className="min-w-0 space-y-1">
      <label htmlFor={id} className="block text-xs font-medium text-[#475569]">
        {label}
      </label>
      <input
        id={id}
        type="number"
        required
        min={min}
        max={max}
        step={step}
        value={shown}
        onChange={(e) => {
          setText(e.target.value);
          onChange(Number(e.target.value));
        }}
        aria-describedby={describedBy}
        className="w-full rounded-md border border-[#CBD5E1] bg-white px-2.5 py-1.5 text-sm font-mono-metric"
      />
    </div>
  );
}
