import { isValidReserve, MAX_RESERVE_BOXES } from "@/components/room-form/defaults";
import { ModuleSection, type ModuleFieldsProps } from "@/components/room-form/ModuleSection";
import type { AdhesiveType, LayingPattern, TilingConfig } from "@/types/domain";

interface TileBoxFieldsProps {
  id: string;
  legend: string;
  boxArea: number;
  reserve: number;
  onBoxArea: (value: number) => void;
  onReserve: (value: number) => void;
}

function TileBoxFields({ id, legend, boxArea, reserve, onBoxArea, onReserve }: TileBoxFieldsProps) {
  const invalid = !isValidReserve(reserve);
  return (
    <fieldset className="min-w-0 rounded-md border border-[#E2E8F0] bg-[#F8FAFC] px-3 pb-3 pt-1">
      <legend className="px-1 text-xs font-semibold text-[#0F172A]">{legend}</legend>
      <div className="grid grid-cols-2 gap-3">
        <div className="space-y-1">
          <label htmlFor={`${id}-box-area`} className="block text-xs font-medium text-[#475569]">
            m² por caixa
          </label>
          <input
            id={`${id}-box-area`}
            type="number"
            min={0.2}
            max={20}
            step="0.01"
            value={boxArea}
            onChange={(e) => onBoxArea(Number(e.target.value) || 2)}
            className="w-full rounded-md border border-[#CBD5E1] bg-white px-2.5 py-1.5 text-sm font-mono-metric"
          />
        </div>
        <div className="space-y-1">
          <label htmlFor={`${id}-reserve`} className="block text-xs font-medium text-[#475569]">
            Reserva (caixas)
          </label>
          <input
            id={`${id}-reserve`}
            type="number"
            min={0}
            max={MAX_RESERVE_BOXES}
            step={1}
            value={reserve}
            onChange={(e) => onReserve(Number(e.target.value))}
            aria-invalid={invalid}
            aria-describedby={`${id}-reserve-hint`}
            className="w-full rounded-md border border-[#CBD5E1] bg-white px-2.5 py-1.5 text-sm font-mono-metric aria-invalid:border-[#B91C1C]"
          />
        </div>
      </div>
      <p
        id={`${id}-reserve-hint`}
        className={`mt-1.5 text-[11px] ${invalid ? "font-medium text-[#B91C1C]" : "text-[#64748B]"}`}
      >
        {invalid
          ? `A reserva deve ser um número inteiro de 0 a ${MAX_RESERVE_BOXES}.`
          : "A reserva soma caixas inteiras deste cômodo, além da perda."}
      </p>
    </fieldset>
  );
}

export function TilingFields({ config, setConfig }: ModuleFieldsProps<TilingConfig>) {
  return (
    <ModuleSection
      title="C. Pisos e Azulejos (Caixas, Argamassa Colante e Rejunte)"
      config={config}
      setConfig={setConfig}
    >
      <div className="space-y-3 pt-2 border-t border-[#E2E8F0]">
        <div className="flex flex-wrap gap-5">
          <label className="inline-flex items-center gap-2 text-xs font-medium text-[#0F172A]">
            <input
              type="checkbox"
              checked={config.floor_enabled}
              onChange={(e) => setConfig((p) => ({ ...p, floor_enabled: e.target.checked }))}
              className="h-4 w-4 accent-[#C2410C]"
            />
            Aplicar no piso
          </label>
          <label className="inline-flex items-center gap-2 text-xs font-medium text-[#0F172A]">
            <input
              type="checkbox"
              checked={config.wall_enabled}
              onChange={(e) => setConfig((p) => ({ ...p, wall_enabled: e.target.checked }))}
              className="h-4 w-4 accent-[#C2410C]"
            />
            Aplicar nas paredes (azulejo)
          </label>
        </div>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          {config.floor_enabled && (
            <TileBoxFields
              id="floor"
              legend="Caixas do piso"
              boxArea={config.box_area_m2}
              reserve={config.floor_reserve_boxes ?? 0}
              onBoxArea={(value) => setConfig((p) => ({ ...p, box_area_m2: value }))}
              onReserve={(value) => setConfig((p) => ({ ...p, floor_reserve_boxes: value }))}
            />
          )}
          {config.wall_enabled && (
            <TileBoxFields
              id="wall"
              legend="Caixas da parede"
              boxArea={config.wall_box_area_m2 ?? config.box_area_m2}
              reserve={config.wall_reserve_boxes ?? 0}
              onBoxArea={(value) => setConfig((p) => ({ ...p, wall_box_area_m2: value }))}
              onReserve={(value) => setConfig((p) => ({ ...p, wall_reserve_boxes: value }))}
            />
          )}
        </div>
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
          <div className="space-y-1">
            <label className="block text-xs font-medium text-[#475569]">Paginação</label>
            <select
              value={config.laying_pattern}
              onChange={(e) => {
                const pattern = e.target.value as LayingPattern;
                setConfig((p) => ({
                  ...p,
                  laying_pattern: pattern,
                  loss_pct: pattern === "DIAGONAL" ? 15 : 10,
                }));
              }}
              className="w-full rounded-md border border-[#CBD5E1] bg-white px-2.5 py-1.5 text-sm"
            >
              <option value="RETO">Reto (padrão 10%)</option>
              <option value="DIAGONAL">Diagonal (padrão 15%)</option>
            </select>
          </div>
          <div className="space-y-1">
            <label className="block text-xs font-medium text-[#475569]">Perda/quebra (%)</label>
            <input
              type="number"
              min={0}
              max={50}
              step="0.5"
              value={config.loss_pct ?? (config.laying_pattern === "DIAGONAL" ? 15 : 10)}
              onChange={(e) =>
                setConfig((p) => ({ ...p, loss_pct: Number(e.target.value) || 0 }))
              }
              className="w-full rounded-md border border-[#CBD5E1] px-2.5 py-1.5 text-sm font-mono-metric"
            />
          </div>
          <div className="space-y-1">
            <label className="block text-xs font-medium text-[#475569]">Argamassa colante</label>
            <select
              value={config.adhesive_type}
              onChange={(e) =>
                setConfig((p) => ({ ...p, adhesive_type: e.target.value as AdhesiveType }))
              }
              className="w-full rounded-md border border-[#CBD5E1] bg-white px-2.5 py-1.5 text-sm"
            >
              <option value="AC-I">AC-I (interno comum)</option>
              <option value="AC-II">AC-II (áreas úmidas/externas)</option>
              <option value="AC-III">AC-III (porcelanato / alta aderência)</option>
            </select>
          </div>
          <div className="space-y-1">
            <label className="block text-xs font-medium text-[#475569]">Consumo arg. (kg/m²)</label>
            <input
              type="number"
              min={1}
              max={20}
              step="0.5"
              value={config.adhesive_consumption_kg_m2}
              onChange={(e) =>
                setConfig((p) => ({
                  ...p,
                  adhesive_consumption_kg_m2: Number(e.target.value) || 5,
                }))
              }
              className="w-full rounded-md border border-[#CBD5E1] px-2.5 py-1.5 text-sm font-mono-metric"
            />
          </div>
          <div className="space-y-1">
            <label className="block text-xs font-medium text-[#475569]">Rejunte (kg/m²)</label>
            <input
              type="number"
              min={0.1}
              max={5}
              step="0.1"
              value={config.grout_consumption_kg_m2}
              onChange={(e) =>
                setConfig((p) => ({
                  ...p,
                  grout_consumption_kg_m2: Number(e.target.value) || 0.5,
                }))
              }
              className="w-full rounded-md border border-[#CBD5E1] px-2.5 py-1.5 text-sm font-mono-metric"
            />
          </div>
        </div>
      </div>
    </ModuleSection>
  );
}
