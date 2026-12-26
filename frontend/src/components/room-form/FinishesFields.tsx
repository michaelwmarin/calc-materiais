import type { ReactNode } from "react";
import { FINISH_LIMITS } from "@/components/room-form/defaults";
import { ModuleSection, type ModuleFieldsProps } from "@/components/room-form/ModuleSection";
import { NumberField } from "@/components/room-form/NumberField";
import { formatNumber } from "@/lib/format";
import type { BaseboardUnit, FinishesConfig, Opening, PieceUnit, SurfaceType } from "@/types/domain";

interface FinishesFieldsProps extends ModuleFieldsProps<FinishesConfig> {
  openings: Opening[];
  surfaceType: SurfaceType;
}

interface FinishGroupProps {
  label: string;
  enabled: boolean;
  onToggle: (enabled: boolean) => void;
  children: ReactNode;
}

function FinishGroup({ label, enabled, onToggle, children }: FinishGroupProps) {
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

interface UnitSelectProps<T extends string> {
  id: string;
  value: T;
  options: Record<T, string>;
  onChange: (value: T) => void;
}

function UnitSelect<T extends string>({ id, value, options, onChange }: UnitSelectProps<T>) {
  return (
    <div className="min-w-0 space-y-1">
      <label htmlFor={id} className="block text-xs font-medium text-[#475569]">
        Compra por
      </label>
      <select
        id={id}
        value={value}
        onChange={(e) => onChange(e.target.value as T)}
        className="w-full rounded-md border border-[#CBD5E1] bg-white px-2 py-1.5 text-sm"
      >
        {(Object.entries(options) as [T, string][]).map(([option, label]) => (
          <option key={option} value={option}>
            {label}
          </option>
        ))}
      </select>
    </div>
  );
}

const BASEBOARD_UNITS: Record<BaseboardUnit, string> = { BARRA: "Barra", METRO: "Metro" };
const PIECE_UNITS: Record<PieceUnit, string> = { UN: "Peça", METRO: "Metro" };
const GRID_CLASS = "grid grid-cols-2 gap-3 sm:grid-cols-4";

export function FinishesFields({ config, setConfig, openings, surfaceType }: FinishesFieldsProps) {
  const { baseboard, threshold, sill } = config;
  const change = <K extends "baseboard" | "threshold" | "sill">(key: K, changes: Partial<FinishesConfig[K]>) =>
    setConfig((p) => ({ ...p, [key]: { ...p[key], ...changes } }));

  const count = (kind: Opening["kind"]) =>
    openings.reduce((sum, o) => sum + (o.kind === kind ? o.quantity : 0), 0);
  const doors = count("porta");
  const windows = count("janela");
  const doorsWidth = openings.reduce((sum, o) => sum + (o.kind === "porta" ? o.width_m * o.quantity : 0), 0);

  return (
    <ModuleSection
      title="E. Rodapés, Soleiras e Peitoris"
      config={config}
      setConfig={setConfig}
    >
      <div className="space-y-3 pt-2 border-t border-[#E2E8F0]">
        {surfaceType === "AMBIENTE" && (
          <FinishGroup
            label="Rodapé"
            enabled={baseboard.enabled}
            onToggle={(enabled) => change("baseboard", { enabled })}
          >
            <div className={GRID_CLASS}>
              <UnitSelect
                id="baseboard-unit"
                value={baseboard.unit}
                options={BASEBOARD_UNITS}
                onChange={(unit) => change("baseboard", { unit })}
              />
              {baseboard.unit === "BARRA" && (
                <NumberField
                  id="baseboard-bar"
                  label="Barra (m)"
                  value={baseboard.bar_length_m}
                  {...FINISH_LIMITS.bar_length_m}
                  onChange={(bar_length_m) => change("baseboard", { bar_length_m })}
                />
              )}
              <NumberField
                id="baseboard-height"
                label="Altura (cm)"
                value={baseboard.height_cm}
                {...FINISH_LIMITS.height_cm}
                step="0.1"
                onChange={(height_cm) => change("baseboard", { height_cm })}
              />
              <NumberField
                id="baseboard-loss"
                label="Perda (%)"
                value={baseboard.loss_pct}
                {...FINISH_LIMITS.loss_pct}
                step="0.5"
                onChange={(loss_pct) => change("baseboard", { loss_pct })}
              />
              {doors === 0 && (
                <NumberField
                  id="baseboard-doors"
                  label="Portas, total (m)"
                  value={baseboard.doors_width_m}
                  {...FINISH_LIMITS.doors_width_m}
                  onChange={(doors_width_m) => change("baseboard", { doors_width_m })}
                  describedBy="baseboard-hint"
                />
              )}
            </div>
            <p
              id="baseboard-hint"
              className={`text-xs ${doors === 0 && !baseboard.doors_width_m ? "text-[#92400E]" : "text-[#475569]"}`}
            >
              {doors > 0
                ? `Perímetro menos ${formatNumber(doorsWidth)} m das portas da lista.`
                : baseboard.doors_width_m
                  ? `Perímetro menos ${formatNumber(baseboard.doors_width_m)} m de portas, informados aqui.`
                  : "Sem portas na lista, o rodapé usa o perímetro inteiro. Liste as portas ou informe a largura total delas."}
            </p>
          </FinishGroup>
        )}

        <FinishGroup
          label="Soleira"
          enabled={threshold.enabled}
          onToggle={(enabled) => change("threshold", { enabled })}
        >
          <div className={GRID_CLASS}>
            <UnitSelect
              id="threshold-unit"
              value={threshold.unit}
              options={PIECE_UNITS}
              onChange={(unit) => change("threshold", { unit })}
            />
            {doors === 0 && (
              <>
                <NumberField
                  id="threshold-quantity"
                  label="Quantidade"
                  value={threshold.quantity}
                  {...FINISH_LIMITS.quantity}
                  step="1"
                  onChange={(quantity) => change("threshold", { quantity })}
                  describedBy="threshold-hint"
                />
                <NumberField
                  id="threshold-width"
                  label="Comprimento (m)"
                  value={threshold.width_m}
                  {...FINISH_LIMITS.width_m}
                  onChange={(width_m) => change("threshold", { width_m })}
                />
              </>
            )}
            <NumberField
              id="threshold-depth"
              label="Largura (cm)"
              value={threshold.depth_cm}
              {...FINISH_LIMITS.depth_cm}
              step="0.1"
              onChange={(depth_cm) => change("threshold", { depth_cm })}
            />
            <NumberField
              id="threshold-loss"
              label="Perda (%)"
              value={threshold.loss_pct}
              {...FINISH_LIMITS.loss_pct}
              step="0.5"
              onChange={(loss_pct) => change("threshold", { loss_pct })}
            />
          </div>
          <p id="threshold-hint" className="text-xs text-[#475569]">
            {doors > 0
              ? `Uma por porta da lista: ${doors} ${doors === 1 ? "peça" : "peças"}. Se a porta liga dois cômodos, use a soleira em só um deles.`
              : "Sem portas na lista, informe a quantidade e o comprimento das soleiras."}
          </p>
        </FinishGroup>

        <FinishGroup
          label="Peitoril"
          enabled={sill.enabled}
          onToggle={(enabled) => change("sill", { enabled })}
        >
          <div className={GRID_CLASS}>
            <UnitSelect
              id="sill-unit"
              value={sill.unit}
              options={PIECE_UNITS}
              onChange={(unit) => change("sill", { unit })}
            />
            <NumberField
              id="sill-side"
              label="Sobra por lado (m)"
              value={sill.side_m}
              {...FINISH_LIMITS.side_m}
              onChange={(side_m) => change("sill", { side_m })}
            />
            <NumberField
              id="sill-depth"
              label="Largura (cm)"
              value={sill.depth_cm}
              {...FINISH_LIMITS.depth_cm}
              step="0.1"
              onChange={(depth_cm) => change("sill", { depth_cm })}
            />
            <NumberField
              id="sill-loss"
              label="Perda (%)"
              value={sill.loss_pct}
              {...FINISH_LIMITS.loss_pct}
              step="0.5"
              onChange={(loss_pct) => change("sill", { loss_pct })}
            />
          </div>
          <p className={`text-xs ${windows === 0 ? "text-[#92400E]" : "text-[#475569]"}`}>
            {windows > 0
              ? `Um por janela da lista: ${windows} ${windows === 1 ? "peça" : "peças"}, com a sobra dos dois lados.`
              : "O peitoril usa as janelas da lista. Adicione ao menos uma em “Portas e janelas”."}
          </p>
        </FinishGroup>
      </div>
    </ModuleSection>
  );
}
