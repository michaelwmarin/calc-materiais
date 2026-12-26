import { ModuleSection, type ModuleFieldsProps } from "@/components/room-form/ModuleSection";
import type { MortarMix, PlasterConfig, ScreedConfig } from "@/types/domain";

const SCREED_INPUT_CLASS =
  "w-full rounded border border-[#CBD5E1] bg-white px-2 py-1 text-xs font-mono-metric";

/** O que só o contrapiso tem: nivelamento da base e perda própria. */
function ScreedFields({ config, setConfig }: ModuleFieldsProps<PlasterConfig>) {
  const change = (changes: Partial<ScreedConfig>) =>
    setConfig((p) => ({ ...p, contrapiso: { ...p.contrapiso, ...changes } }));
  return (
    <>
      <div className="space-y-1">
        <label htmlFor="screed-leveling" className="block text-[11px] text-[#475569]">
          Regularização (mm)
        </label>
        <input
          id="screed-leveling"
          type="number"
          min={0}
          max={100}
          step="0.5"
          value={config.contrapiso.leveling_mm}
          onChange={(e) => change({ leveling_mm: Number(e.target.value) || 0 })}
          aria-describedby="screed-hint"
          className={SCREED_INPUT_CLASS}
        />
      </div>
      <div className="space-y-1">
        <label htmlFor="screed-loss" className="block text-[11px] text-[#475569]">
          Perda própria (%)
        </label>
        <input
          id="screed-loss"
          type="number"
          min={0}
          max={50}
          step="0.5"
          value={config.contrapiso.loss_pct ?? ""}
          placeholder={`${config.loss_pct} (geral)`}
          onChange={(e) => change({ loss_pct: e.target.value === "" ? null : Number(e.target.value) })}
          aria-describedby="screed-hint"
          className={SCREED_INPUT_CLASS}
        />
      </div>
      <p id="screed-hint" className="col-span-full text-[11px] text-[#64748B]">
        Regularização é a espessura média extra para nivelar o piso. Sem perda própria, vale a perda
        geral. A água estimada aparece em “Ver cálculo”, no cimento da lista.
      </p>
    </>
  );
}

export function PlasterFields({ config, setConfig }: ModuleFieldsProps<PlasterConfig>) {
  return (
    <ModuleSection
      title="B. Revestimento de Base (Chapisco, Reboco e Contrapiso)"
      config={config}
      setConfig={setConfig}
    >
      <div className="space-y-3 pt-2 border-t border-[#E2E8F0]">
        {(["chapisco", "reboco", "contrapiso"] as const).map((layerKey) => {
          const layer = config[layerKey];
          const label =
            layerKey === "chapisco"
              ? "Chapisco"
              : layerKey === "reboco"
                ? "Reboco / Emboço"
                : "Contrapiso";
          return (
            <div
              key={layerKey}
              className="grid grid-cols-2 gap-2 items-end sm:grid-cols-5 bg-[#F8FAFC] p-2.5 rounded"
            >
              <label className="inline-flex items-center gap-2 text-xs font-semibold text-[#0F172A] pb-1.5">
                <input
                  type="checkbox"
                  checked={layer.enabled}
                  onChange={(e) =>
                    setConfig((p) => ({
                      ...p,
                      [layerKey]: { ...p[layerKey], enabled: e.target.checked },
                    }))
                  }
                  className="h-4 w-4 accent-[#C2410C]"
                />
                {label}
              </label>
              <div className="space-y-1">
                <label className="block text-[11px] text-[#475569]">Espessura (mm)</label>
                <input
                  type="number"
                  min={1}
                  max={150}
                  value={layer.thickness_mm}
                  onChange={(e) =>
                    setConfig((p) => ({
                      ...p,
                      [layerKey]: { ...p[layerKey], thickness_mm: Number(e.target.value) || 5 },
                    }))
                  }
                  className="w-full rounded border border-[#CBD5E1] bg-white px-2 py-1 text-xs font-mono-metric"
                />
              </div>
              <div className="space-y-1">
                <label className="block text-[11px] text-[#475569]">Traço</label>
                <select
                  value={layer.mix}
                  onChange={(e) =>
                    setConfig((p) => ({
                      ...p,
                      [layerKey]: { ...p[layerKey], mix: e.target.value as MortarMix },
                    }))
                  }
                  className="w-full rounded border border-[#CBD5E1] bg-white px-2 py-1 text-xs"
                >
                  <option value="1:3">1:3</option>
                  <option value="1:4">1:4</option>
                  <option value="1:6">1:6</option>
                  <option value="1:2:8">1:2:8</option>
                </select>
              </div>
              {layerKey !== "contrapiso" && (
                <div className="space-y-1">
                  <label className="block text-[11px] text-[#475569]">Faces</label>
                  <select
                    value={layer.faces}
                    onChange={(e) =>
                      setConfig((p) => ({
                        ...p,
                        [layerKey]: { ...p[layerKey], faces: Number(e.target.value) },
                      }))
                    }
                    className="w-full rounded border border-[#CBD5E1] bg-white px-2 py-1 text-xs"
                  >
                    <option value={1}>1 face</option>
                    <option value={2}>2 faces</option>
                  </select>
                </div>
              )}
              {layerKey === "contrapiso" && (
                <ScreedFields config={config} setConfig={setConfig} />
              )}
            </div>
          );
        })}
        <div className="w-36 space-y-1">
          <label className="block text-xs font-medium text-[#475569]">Perda geral (%)</label>
          <input
            type="number"
            min={0}
            max={50}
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
