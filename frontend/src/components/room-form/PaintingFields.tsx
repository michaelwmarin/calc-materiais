import { ModuleSection, type ModuleFieldsProps } from "@/components/room-form/ModuleSection";
import type { PaintingConfig, PuttyType, SurfaceType } from "@/types/domain";

interface PaintingFieldsProps extends ModuleFieldsProps<PaintingConfig> {
  surfaceType: SurfaceType;
}

export function PaintingFields({ config, setConfig, surfaceType }: PaintingFieldsProps) {
  return (
    <ModuleSection
      title="D. Pintura (Selador, Massa e Tinta em Latas 18 L / Galões 3,6 L)"
      config={config}
      setConfig={setConfig}
    >
      <div className="space-y-3 pt-2 border-t border-[#E2E8F0]">
        <div className="flex flex-wrap gap-5">
          <label className="inline-flex items-center gap-2 text-xs font-medium text-[#0F172A]">
            <input
              type="checkbox"
              checked={config.include_walls}
              onChange={(e) => setConfig((p) => ({ ...p, include_walls: e.target.checked }))}
              className="h-4 w-4 accent-[#C2410C]"
            />
            Paredes
          </label>
          {surfaceType === "AMBIENTE" && (
            <label className="inline-flex items-center gap-2 text-xs font-medium text-[#0F172A]">
              <input
                type="checkbox"
                checked={config.include_ceiling}
                onChange={(e) =>
                  setConfig((p) => ({ ...p, include_ceiling: e.target.checked }))
                }
                className="h-4 w-4 accent-[#C2410C]"
              />
              Teto
            </label>
          )}
          <label className="inline-flex items-center gap-2 text-xs font-medium text-[#0F172A]">
            <input
              type="checkbox"
              checked={config.include_sealer}
              onChange={(e) => setConfig((p) => ({ ...p, include_sealer: e.target.checked }))}
              className="h-4 w-4 accent-[#C2410C]"
            />
            Selador / Fundo
          </label>
        </div>

        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
          <div className="space-y-1">
            <label className="block text-xs font-medium text-[#475569]">Demãos de tinta</label>
            <input
              type="number"
              min={1}
              max={6}
              value={config.coats}
              onChange={(e) =>
                setConfig((p) => ({ ...p, coats: Number(e.target.value) || 2 }))
              }
              className="w-full rounded-md border border-[#CBD5E1] px-2.5 py-1.5 text-sm font-mono-metric"
            />
          </div>
          <div className="space-y-1">
            <label className="block text-xs font-medium text-[#475569]">Rendimento (m²/L)</label>
            <input
              type="number"
              min={2}
              max={30}
              step="0.5"
              value={config.paint_yield_m2_per_l}
              onChange={(e) =>
                setConfig((p) => ({
                  ...p,
                  paint_yield_m2_per_l: Number(e.target.value) || 10,
                }))
              }
              className="w-full rounded-md border border-[#CBD5E1] px-2.5 py-1.5 text-sm font-mono-metric"
            />
          </div>
          <div className="space-y-1">
            <label className="block text-xs font-medium text-[#475569]">Massa</label>
            <select
              value={config.putty_type}
              onChange={(e) =>
                setConfig((p) => ({ ...p, putty_type: e.target.value as PuttyType }))
              }
              className="w-full rounded-md border border-[#CBD5E1] bg-white px-2.5 py-1.5 text-sm"
            >
              <option value="MASSA_CORRIDA">Massa corrida (interna)</option>
              <option value="MASSA_ACRILICA">Massa acrílica (úmida/externa)</option>
              <option value="NENHUMA">Sem massa</option>
            </select>
          </div>
          {surfaceType === "MURO" && (
            <div className="space-y-1">
              <label className="block text-xs font-medium text-[#475569]">Faces pintadas</label>
              <select
                value={config.wall_faces}
                onChange={(e) =>
                  setConfig((p) => ({ ...p, wall_faces: Number(e.target.value) }))
                }
                className="w-full rounded-md border border-[#CBD5E1] bg-white px-2.5 py-1.5 text-sm"
              >
                <option value={1}>1 face</option>
                <option value={2}>2 faces</option>
              </select>
            </div>
          )}
          <div className="space-y-1">
            <label className="block text-xs font-medium text-[#475569]">Perda (%)</label>
            <input
              type="number"
              min={0}
              max={50}
              step="0.5"
              value={config.loss_pct}
              onChange={(e) =>
                setConfig((p) => ({ ...p, loss_pct: Number(e.target.value) || 0 }))
              }
              className="w-full rounded-md border border-[#CBD5E1] px-2.5 py-1.5 text-sm font-mono-metric"
            />
          </div>
        </div>
      </div>
    </ModuleSection>
  );
}
