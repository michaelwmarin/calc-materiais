import { ModuleSection, type ModuleFieldsProps } from "@/components/room-form/ModuleSection";
import type { BlockType, MasonryConfig, MortarMix } from "@/types/domain";

export function MasonryFields({ config, setConfig }: ModuleFieldsProps<MasonryConfig>) {
  return (
    <ModuleSection
      title="A. Alvenaria (Blocos e Argamassa)"
      config={config}
      setConfig={setConfig}
    >
      <div className="grid grid-cols-1 gap-3 pt-2 border-t border-[#E2E8F0] sm:grid-cols-3">
        <div className="space-y-1">
          <label className="block text-xs font-medium text-[#475569]">Tipo de bloco</label>
          <select
            value={config.block_type}
            onChange={(e) =>
              setConfig((p) => ({ ...p, block_type: e.target.value as BlockType }))
            }
            className="w-full rounded-md border border-[#CBD5E1] bg-white px-2.5 py-1.5 text-sm"
          >
            <option value="CERAMICO_9x19x19">Cerâmico 9x19x19 cm</option>
            <option value="CERAMICO_14x19x19">Cerâmico 14x19x19 cm</option>
            <option value="CONCRETO_14x19x39">Bloco de concreto 14x19x39 cm</option>
            <option value="TIJOLO_MACICO">Tijolo maciço 5x10x20 cm</option>
          </select>
        </div>
        <div className="space-y-1">
          <label className="block text-xs font-medium text-[#475569]">Traço argamassa</label>
          <select
            value={config.mortar_mix}
            onChange={(e) =>
              setConfig((p) => ({ ...p, mortar_mix: e.target.value as MortarMix }))
            }
            className="w-full rounded-md border border-[#CBD5E1] bg-white px-2.5 py-1.5 text-sm"
          >
            <option value="1:6">1:6 (cimento:areia)</option>
            <option value="1:2:8">1:2:8 (cimento:cal:areia)</option>
            <option value="1:1:6">1:1:6 (cimento:cal:areia)</option>
          </select>
        </div>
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
    </ModuleSection>
  );
}
