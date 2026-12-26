import { Plus, Trash } from "@phosphor-icons/react";
import { MAX_OPENINGS, newOpening, openingsArea } from "@/components/room-form/defaults";
import { NumberField } from "@/components/room-form/NumberField";
import { formatNumber } from "@/lib/format";
import type { ExtrasConfig, Opening, OpeningKind } from "@/types/domain";

type OpeningsConfig = Pick<ExtrasConfig, "openings" | "openings_source">;

interface OpeningsFieldsProps {
  extras: OpeningsConfig;
  /** Área digitada no campo de desconto, usada quando a lista não vale. */
  manualArea: string;
  onChange: (changes: Partial<OpeningsConfig>) => void;
}

/** Lista opcional de portas e janelas, e de onde sai a área descontada das paredes. */
export function OpeningsFields({ extras, manualArea, onChange }: OpeningsFieldsProps) {
  const { openings, openings_source: source } = extras;
  const full = openings.length >= MAX_OPENINGS;
  const area = formatNumber(openingsArea(openings));

  const add = (kind: OpeningKind) => onChange({ openings: [...openings, newOpening(kind)] });
  const change = (index: number, changes: Partial<Opening>) =>
    onChange({ openings: openings.map((o, i) => (i === index ? { ...o, ...changes } : o)) });

  return (
    <fieldset className="min-w-0 space-y-3 rounded-md border border-[#E2E8F0] bg-[#F8FAFC] p-4">
      <legend className="sr-only">Portas e janelas</legend>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="min-w-0">
          <div className="text-sm font-semibold text-[#0F172A]">Portas e janelas (opcional)</div>
          <p className="text-xs text-[#475569]">
            {openings.length === 0
              ? "Liste os vãos para somar a área e calcular rodapés, soleiras, peitoris e a subida da impermeabilização."
              : `Área da lista: ${area} m²`}
          </p>
        </div>
        <div className="flex gap-2">
          {(["porta", "janela"] as const).map((kind) => (
            <button
              key={kind}
              type="button"
              disabled={full}
              onClick={() => add(kind)}
              className="inline-flex items-center gap-1 rounded-md border border-[#CBD5E1] bg-white px-3 py-1.5 text-xs font-semibold text-[#0F172A] hover:bg-[#F1F5F9] disabled:opacity-60 cursor-pointer"
            >
              <Plus size={14} />
              {kind === "porta" ? "Porta" : "Janela"}
            </button>
          ))}
        </div>
      </div>

      {openings.length > 0 && (
        <>
          <ul className="space-y-3">
            {openings.map((opening, index) => {
              const id = `opening-${index}`;
              const name = `${opening.kind === "porta" ? "porta" : "janela"} ${index + 1}`;
              return (
                <li
                  key={index}
                  className="grid grid-cols-2 items-end gap-2 rounded-md border border-[#E2E8F0] bg-white p-3 sm:grid-cols-[1fr_1fr_1fr_0.8fr_1.6fr_auto]"
                >
                  <div className="min-w-0 space-y-1">
                    <label htmlFor={`${id}-kind`} className="block text-xs font-medium text-[#475569]">
                      Tipo
                    </label>
                    <select
                      id={`${id}-kind`}
                      value={opening.kind}
                      onChange={(e) => change(index, { kind: e.target.value as OpeningKind })}
                      className="w-full rounded-md border border-[#CBD5E1] bg-white px-2 py-1.5 text-sm"
                    >
                      <option value="porta">Porta</option>
                      <option value="janela">Janela</option>
                    </select>
                  </div>
                  <NumberField
                    id={`${id}-width`}
                    label="Largura (m)"
                    value={opening.width_m}
                    min={0.01}
                    max={20}
                    onChange={(width_m) => change(index, { width_m })}
                  />
                  <NumberField
                    id={`${id}-height`}
                    label="Altura (m)"
                    value={opening.height_m}
                    min={0.01}
                    max={10}
                    onChange={(height_m) => change(index, { height_m })}
                  />
                  <NumberField
                    id={`${id}-quantity`}
                    label="Qtd."
                    value={opening.quantity}
                    min={1}
                    max={50}
                    step="1"
                    onChange={(quantity) => change(index, { quantity })}
                  />
                  <div className="min-w-0 space-y-1">
                    <label htmlFor={`${id}-label`} className="block text-xs font-medium text-[#475569]">
                      Descrição
                    </label>
                    <input
                      id={`${id}-label`}
                      type="text"
                      maxLength={60}
                      value={opening.label}
                      onChange={(e) => change(index, { label: e.target.value })}
                      placeholder="Opcional"
                      className="w-full rounded-md border border-[#CBD5E1] bg-white px-2.5 py-1.5 text-sm"
                    />
                  </div>
                  <button
                    type="button"
                    onClick={() => onChange({ openings: openings.filter((_, i) => i !== index) })}
                    aria-label={`Remover ${name}`}
                    className="inline-flex h-[34px] items-center justify-center rounded-md border border-[#FECACA] px-2.5 text-[#B91C1C] hover:bg-[#FEF2F2] cursor-pointer"
                  >
                    <Trash size={16} />
                  </button>
                </li>
              );
            })}
          </ul>
          {full && <p className="text-xs text-[#475569]">Limite de {MAX_OPENINGS} linhas por cômodo.</p>}
          <label className="flex items-start gap-2 text-sm text-[#0F172A] cursor-pointer">
            <input
              id="openings-source"
              type="checkbox"
              checked={source === "LISTA"}
              onChange={(e) => onChange({ openings_source: e.target.checked ? "LISTA" : "MANUAL" })}
              className="mt-0.5 h-4 w-4 shrink-0 accent-[#C2410C]"
            />
            <span className="min-w-0">
              Usar a área da lista no desconto de vãos
              <span className="block text-xs text-[#475569]">
                {source === "LISTA"
                  ? `Desconta ${area} m². O valor manual (${formatNumber(Number(manualArea) || 0)} m²) fica guardado e não é somado.`
                  : `Desconta o valor manual (${formatNumber(Number(manualArea) || 0)} m²). A lista serve só para rodapés, soleiras e peitoris.`}
              </span>
            </span>
          </label>
        </>
      )}
    </fieldset>
  );
}
