import type { RoomPayload, SurfaceType } from "@/types/domain";

/** Medidas como foram digitadas: só viram número ao salvar. */
export interface RoomGeometry {
  name: string;
  surfaceType: SurfaceType;
  widthM: string;
  lengthM: string;
  heightM: string;
  openingsM2: string;
}

export const DEFAULT_GEOMETRY: RoomGeometry = {
  name: "",
  surfaceType: "AMBIENTE",
  widthM: "3.5",
  lengthM: "4.0",
  heightM: "2.7",
  openingsM2: "3.2",
};

export function fillGeometry(room: RoomPayload): RoomGeometry {
  return {
    name: room.name,
    surfaceType: room.surface_type,
    widthM: String(room.width_m),
    lengthM: String(room.length_m),
    heightM: String(room.ceiling_height_m),
    openingsM2: String(room.openings_area_m2),
  };
}

interface GeometryFieldsProps {
  geometry: RoomGeometry;
  onChange: (changes: Partial<RoomGeometry>) => void;
  /** A lista de vãos está no lugar da área manual, que fica guardada. */
  openingsFromList: boolean;
}

export function GeometryFields({ geometry, onChange, openingsFromList }: GeometryFieldsProps) {
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <div className="sm:col-span-2 space-y-1.5">
          <label htmlFor="room-name" className="block text-sm font-medium text-[#0F172A]">
            Nome do cômodo / superfície *
          </label>
          <input
            id="room-name"
            type="text"
            required
            value={geometry.name}
            onChange={(e) => onChange({ name: e.target.value })}
            placeholder="Ex.: Sala de Estar, Banheiro, Muro Frontal"
            className="w-full rounded-md border border-[#CBD5E1] px-3 py-2 text-sm text-[#0F172A]"
          />
        </div>
        <div className="space-y-1.5">
          <label htmlFor="room-surface" className="block text-sm font-medium text-[#0F172A]">
            Tipo de geometria
          </label>
          <select
            id="room-surface"
            value={geometry.surfaceType}
            onChange={(e) => onChange({ surfaceType: e.target.value as SurfaceType })}
            className="w-full rounded-md border border-[#CBD5E1] bg-white px-3 py-2 text-sm text-[#0F172A]"
          >
            <option value="AMBIENTE">Ambiente (4 paredes + piso/teto)</option>
            <option value="MURO">Muro / Parede linear</option>
          </select>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
        {geometry.surfaceType === "AMBIENTE" && (
          <div className="space-y-1.5">
            <label htmlFor="room-width" className="block text-xs font-semibold text-[#334155]">
              Largura (m)
            </label>
            <input
              id="room-width"
              type="number"
              step="0.01"
              min="0"
              required
              value={geometry.widthM}
              onChange={(e) => onChange({ widthM: e.target.value })}
              className="w-full rounded-md border border-[#CBD5E1] px-3 py-2 text-sm font-mono-metric text-[#0F172A]"
            />
          </div>
        )}
        <div className="space-y-1.5">
          <label htmlFor="room-length" className="block text-xs font-semibold text-[#334155]">
            {geometry.surfaceType === "MURO" ? "Extensão (m)" : "Comprimento (m)"}
          </label>
          <input
            id="room-length"
            type="number"
            step="0.01"
            min="0.1"
            required
            value={geometry.lengthM}
            onChange={(e) => onChange({ lengthM: e.target.value })}
            className="w-full rounded-md border border-[#CBD5E1] px-3 py-2 text-sm font-mono-metric text-[#0F172A]"
          />
        </div>
        <div className="space-y-1.5">
          <label htmlFor="room-height" className="block text-xs font-semibold text-[#334155]">
            {geometry.surfaceType === "MURO" ? "Altura (m)" : "Pé-direito (m)"}
          </label>
          <input
            id="room-height"
            type="number"
            step="0.01"
            min="0.1"
            required
            value={geometry.heightM}
            onChange={(e) => onChange({ heightM: e.target.value })}
            className="w-full rounded-md border border-[#CBD5E1] px-3 py-2 text-sm font-mono-metric text-[#0F172A]"
          />
        </div>
        <div className="space-y-1.5">
          <label htmlFor="room-openings" className="block text-xs font-semibold text-[#334155]">
            Desconto de vãos (m²)
          </label>
          <input
            id="room-openings"
            type="number"
            step="0.01"
            min="0"
            value={geometry.openingsM2}
            disabled={openingsFromList}
            aria-describedby={openingsFromList ? "room-openings-hint" : undefined}
            onChange={(e) => onChange({ openingsM2: e.target.value })}
            className="w-full rounded-md border border-[#CBD5E1] px-3 py-2 text-sm font-mono-metric text-[#0F172A] disabled:bg-[#F1F5F9] disabled:text-[#64748B]"
          />
          {openingsFromList && (
            <p id="room-openings-hint" className="text-[11px] text-[#475569]">
              Em uso: área da lista
            </p>
          )}
        </div>
      </div>
    </div>
  );
}
