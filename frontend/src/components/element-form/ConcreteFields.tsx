import type { Dispatch, SetStateAction } from "react";
import { FIELD_GRID_CLASS, SelectField } from "@/components/room-form/FieldGroup";
import { NumberField } from "@/components/room-form/NumberField";
import {
  changeShape,
  CONCRETE_LIMITS as LIMITS,
  CONCRETE_MIXES,
  CONCRETE_PURPOSES,
  CONCRETE_SHAPES,
  CONCRETE_SUPPLIES,
  concreteVolume,
  MAX_CONCRETE_M3,
  purposesOf,
} from "@/lib/concrete";
import { formatNumber } from "@/lib/format";
import type { ConcreteConfig, ConcretePurpose, ConcreteShape } from "@/types/domain";

type NumberKey = keyof typeof LIMITS;

const MEASURES: Record<ConcreteShape, [NumberKey, string][]> = {
  SAPATA: [
    ["length_m", "Comprimento (m)"],
    ["width_m", "Largura (m)"],
    ["height_m", "Altura (m)"],
  ],
  PILAR: [
    ["length_m", "Seção: lado A (m)"],
    ["width_m", "Seção: lado B (m)"],
    ["height_m", "Altura (m)"],
  ],
  VIGA: [
    ["width_m", "Largura (m)"],
    ["height_m", "Altura (m)"],
    ["length_m", "Comprimento (m)"],
  ],
  LAJE: [["thickness_mm", "Espessura (mm)"]],
  VOLUME: [["volume_m3", "Volume (m³)"]],
};

const SLAB_BASES = { MEDIDAS: "Comprimento × largura", AREA: "Área informada" };

interface ConcreteFieldsProps {
  config: ConcreteConfig;
  setConfig: Dispatch<SetStateAction<ConcreteConfig>>;
}

export function ConcreteFields({ config, setConfig }: ConcreteFieldsProps) {
  const change = (changes: Partial<ConcreteConfig>) => setConfig((prev) => ({ ...prev, ...changes }));
  const numberField = (key: NumberKey, label: string) => (
    <NumberField
      key={key}
      id={`concrete-${key.replaceAll("_", "-")}`}
      label={label}
      value={config[key] ?? 0}
      {...LIMITS[key]}
      step={key === "quantity" ? "1" : "0.01"}
      onChange={(value) => change({ [key]: value })}
    />
  );

  const { shape, supply, mix, area_m2 } = config;
  const purposes: Partial<Record<ConcretePurpose | "NENHUMA", string>> = { NENHUMA: "Nenhuma" };
  for (const purpose of purposesOf(shape)) purposes[purpose] = CONCRETE_PURPOSES[purpose];
  const volume = concreteVolume(config);
  const tooBig = volume > MAX_CONCRETE_M3;

  return (
    <div className="space-y-4">
      <section className="space-y-3 rounded-md border border-[#E2E8F0] p-4">
        <h3 className="text-sm font-semibold text-[#0F172A]">Formato e medidas</h3>
        <div className={FIELD_GRID_CLASS}>
          <div className="col-span-2">
            <SelectField
              id="concrete-shape"
              label="Formato"
              value={shape}
              options={CONCRETE_SHAPES}
              onChange={(next) => setConfig((prev) => changeShape(prev, next))}
            />
          </div>
          {purposesOf(shape).length > 0 && (
            <div className="col-span-2">
              <SelectField
                id="concrete-purpose"
                label="Identificação (opcional)"
                value={config.purpose ?? "NENHUMA"}
                options={purposes as Record<ConcretePurpose | "NENHUMA", string>}
                onChange={(next) => change({ purpose: next === "NENHUMA" ? null : next })}
              />
            </div>
          )}
          {shape === "LAJE" && (
            <div className="col-span-2">
              <SelectField
                id="concrete-slab-base"
                label="Medir por"
                value={area_m2 === null ? "MEDIDAS" : "AREA"}
                options={SLAB_BASES}
                onChange={(base) =>
                  change({
                    area_m2:
                      base === "AREA" ? Math.round(config.length_m * config.width_m * 100) / 100 : null,
                  })
                }
              />
            </div>
          )}
          {shape === "LAJE" &&
            (area_m2 === null
              ? [numberField("length_m", "Comprimento (m)"), numberField("width_m", "Largura (m)")]
              : numberField("area_m2", "Área (m²)"))}
          {MEASURES[shape].map(([key, label]) => numberField(key, label))}
          {numberField("quantity", "Quantidade")}
        </div>
        <p
          role="status"
          className={`rounded px-3 py-2 text-sm ${
            tooBig ? "bg-[#FEF2F2] text-[#B91C1C]" : "bg-[#F0FDFA] text-[#115E59]"
          }`}
        >
          Volume: <strong className="font-mono-metric">{formatNumber(volume, 3)} m³</strong>
          {tooBig ? (
            ` · passa do limite de ${formatNumber(MAX_CONCRETE_M3)} m³, confira as medidas`
          ) : (
            <>
              {" · com perda: "}
              <strong className="font-mono-metric">
                {formatNumber(volume * (1 + config.loss_pct / 100), 3)} m³
              </strong>
            </>
          )}
        </p>
      </section>

      <section className="space-y-3 rounded-md border border-[#E2E8F0] p-4">
        <h3 className="text-sm font-semibold text-[#0F172A]">Fornecimento</h3>
        <div className={FIELD_GRID_CLASS}>
          <div className="col-span-2">
            <SelectField
              id="concrete-supply"
              label="Concreto"
              value={supply}
              options={CONCRETE_SUPPLIES}
              onChange={(next) => change({ supply: next })}
            />
          </div>
          {supply === "OBRA" && (
            <div className="col-span-2">
              <SelectField
                id="concrete-mix"
                label="Traço (cimento : areia : brita)"
                value={mix}
                options={CONCRETE_MIXES}
                onChange={(next) => change({ mix: next })}
              />
            </div>
          )}
          {supply === "OBRA" &&
            mix === "CUSTOM" && [
              numberField("cement_kg_m3", "Cimento (kg/m³)"),
              numberField("sand_m3_m3", "Areia (m³/m³)"),
              numberField("gravel_m3_m3", "Brita (m³/m³)"),
            ]}
          {supply === "OBRA" && numberField("sand_bulking_pct", "Inchamento da areia (%)")}
          {numberField("loss_pct", "Perda (%)")}
        </div>
        {supply === "OBRA" && (
          <p className="text-xs text-[#475569]">
            Com 0% de inchamento, a areia é a do traço-base, sem correção. Areia úmida ocupa mais volume, conforme a
            umidade e a granulometria: 20 a 30% é só uma referência, meça a da sua obra.
          </p>
        )}
        <p className="text-xs text-[#475569]">
          {supply === "OBRA"
            ? "Consumos aproximados por m³, que variam com a umidade da areia e os materiais. A água é estimada só na memória de cálculo."
            : "O pedido é arredondado para cima em passos de 0,5 m³, no total da obra. Confira o volume mínimo com a concreteira."}{" "}
          O ajuste global da lista, quando ligado, substitui esta perda.
        </p>
      </section>
    </div>
  );
}
