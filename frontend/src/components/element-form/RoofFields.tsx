import type { Dispatch, SetStateAction } from "react";
import { FIELD_GRID_CLASS, FieldGroup, SelectField } from "@/components/room-form/FieldGroup";
import { NumberField } from "@/components/room-form/NumberField";
import { formatNumber } from "@/lib/format";
import {
  changeSystem,
  MAX_ROOF_M2,
  METAL_MODELS,
  METAL_SALES,
  ROOF_BASES,
  ROOF_LIMITS as LIMITS,
  ROOF_SYSTEMS,
  roofGeometry,
  SALE_UNITS,
  sheetFits,
} from "@/lib/roof";
import type { RoofConfig } from "@/types/domain";

type NumberKey = keyof typeof LIMITS;

const WATERS = { "1": "1 água", "2": "2 águas", "4": "4 águas" };
const LINK_CLASS = "font-semibold text-[#C2410C] underline hover:text-[#9A3412] cursor-pointer";
const round2 = (value: number) => Math.round(value * 100) / 100;

interface RoofFieldsProps {
  config: RoofConfig;
  setConfig: Dispatch<SetStateAction<RoofConfig>>;
}

export function RoofFields({ config, setConfig }: RoofFieldsProps) {
  const { system, base, waters } = config;
  const { projected, factor, sloped, suggestedRidge, suggestedGutter } = roofGeometry(config);
  const change = (changes: Partial<RoofConfig>) => setConfig((prev) => ({ ...prev, ...changes }));
  /** A cumeeira sem medida própria acompanha a sugestão: some quando não há nenhuma. */
  const changeShape = (changes: Partial<RoofConfig>) =>
    setConfig((prev) => {
      const next = { ...prev, ...changes };
      if (next.ridge_length_m === null) next.ridge_enabled = roofGeometry(next).suggestedRidge > 0;
      return next;
    });

  const numberField = (key: NumberKey, label: string, value: number = config[key] ?? 0) => (
    <NumberField
      key={key}
      id={`roof-${key.replaceAll("_", "-")}`}
      label={label}
      value={value}
      min={key === "gutter_length_m" || key === "flashing_length_m" ? 0.01 : LIMITS[key].min}
      max={LIMITS[key].max}
      onChange={(next) => change({ [key]: next })}
    />
  );
  const saleField = (key: "ridge_sale" | "trim_sale") => (
    <SelectField
      id={`roof-${key.replace("_", "-")}`}
      label="Comprar por"
      value={config[key]}
      options={SALE_UNITS}
      onChange={(value) => change({ [key]: value })}
    />
  );

  const problem = !sheetFits(config)
    ? "a sobreposição ocupa a chapa quase inteira"
    : sloped > MAX_ROOF_M2
      ? `passa do limite de ${formatNumber(MAX_ROOF_M2)} m²`
      : null;
  const hasWood = config.battens_enabled || config.rafters_enabled || config.purlins_enabled;

  return (
    <div className="space-y-4">
      <section className="space-y-3 rounded-md border border-[#E2E8F0] p-4">
        <h3 className="text-sm font-semibold text-[#0F172A]">Telha e medidas</h3>
        <div className={FIELD_GRID_CLASS}>
          <div className="col-span-2">
            <SelectField
              id="roof-system"
              label="Tipo de telha"
              value={system}
              options={ROOF_SYSTEMS}
              onChange={(next) => setConfig((prev) => changeSystem(prev, next))}
            />
          </div>
          <div className="col-span-2">
            <SelectField
              id="roof-base"
              label="Medir por"
              value={base}
              options={ROOF_BASES}
              onChange={(next) => changeShape({ base: next })}
            />
          </div>
          {base === "AREA" ? (
            numberField("area_m2", "Área inclinada (m²)")
          ) : (
            <>
              {numberField("length_m", "Comprimento (m)")}
              {numberField("width_m", "Largura (m)")}
              {numberField("eave_m", "Beiral (m)")}
              <SelectField
                id="roof-waters"
                label="Número de águas"
                value={String(waters) as keyof typeof WATERS}
                options={WATERS}
                onChange={(next) => changeShape({ waters: Number(next) as RoofConfig["waters"] })}
              />
              {numberField("slope_pct", "Inclinação (%)")}
            </>
          )}
          {numberField("loss_pct", "Perda (%)")}
        </div>
        <p
          role="status"
          className={`rounded px-3 py-2 text-sm ${
            problem ? "bg-[#FEF2F2] text-[#B91C1C]" : "bg-[#F0FDFA] text-[#115E59]"
          }`}
        >
          {projected !== null && factor !== null && (
            <>
              Projeção com beiral: <strong className="font-mono-metric">{formatNumber(projected)} m²</strong> ·
              fator <strong className="font-mono-metric">{formatNumber(factor, 4)}</strong> ·{" "}
            </>
          )}
          Área inclinada: <strong className="font-mono-metric">{formatNumber(sloped)} m²</strong>
          {problem && ` · ${problem}, confira as medidas`}
        </p>
        {base === "PROJECAO" && (
          <p className="text-xs text-[#475569]">
            O beiral vale para os 4 lados. Em telhados recortados ou em L, informe a área inclinada.
          </p>
        )}
      </section>

      <section className="space-y-3 rounded-md border border-[#E2E8F0] p-4">
        <h3 className="text-sm font-semibold text-[#0F172A]">Cobertura</h3>
        <div className={FIELD_GRID_CLASS}>
          {system === "CERAMICA" && numberField("tiles_un_m2", "Telhas (un/m²)")}
          {system === "FIBROCIMENTO" && (
            <>
              {numberField("sheet_width_m", "Largura (m)")}
              {numberField("sheet_length_m", "Comprimento (m)")}
              {numberField("side_overlap_m", "Sobrep. lateral (m)")}
              {numberField("end_overlap_m", "Sobrep. ponta (m)")}
            </>
          )}
          {system === "METALICA" && (
            <>
              <div className="col-span-2">
                <SelectField
                  id="roof-metal-model"
                  label="Modelo"
                  value={config.metal_model}
                  options={METAL_MODELS}
                  onChange={(metal_model) => change({ metal_model })}
                />
              </div>
              <div className="col-span-2">
                <SelectField
                  id="roof-metal-sale"
                  label="Comprar"
                  value={config.metal_sale}
                  options={METAL_SALES}
                  onChange={(metal_sale) => change({ metal_sale })}
                />
              </div>
              {config.metal_sale === "METRO" && numberField("metal_width_m", "Largura útil (m)")}
            </>
          )}
        </div>

        <FieldGroup
          label={waters === 4 && base === "PROJECAO" ? "Cumeeira e espigões" : "Cumeeira"}
          enabled={config.ridge_enabled}
          onToggle={(ridge_enabled) => change({ ridge_enabled })}
        >
          <div className={FIELD_GRID_CLASS}>
            {numberField("ridge_length_m", "Comprimento (m)", config.ridge_length_m ?? round2(suggestedRidge))}
            {system === "CERAMICA" && numberField("ridge_un_m", "Peças por metro")}
            {system === "FIBROCIMENTO" && numberField("ridge_piece_m", "Peça útil (m)")}
            {system === "METALICA" && (
              <>
                {saleField("ridge_sale")}
                {config.ridge_sale === "BARRA" && numberField("ridge_bar_m", "Barra (m)")}
              </>
            )}
          </div>
          <p className="text-xs text-[#475569]">
            {suggestedRidge === 0 ? (
              "Sem sugestão para 1 água ou área informada: digite o comprimento."
            ) : config.ridge_length_m === null ? (
              "Comprimento sugerido pelas medidas. Edite se o seu for outro."
            ) : (
              <button type="button" onClick={() => change({ ridge_length_m: null })} className={LINK_CLASS}>
                Usar o sugerido: {formatNumber(suggestedRidge)} m
              </button>
            )}
          </p>
        </FieldGroup>

        {system !== "CERAMICA" && (
          <FieldGroup
            label="Parafusos de fixação"
            enabled={config.fixers_enabled}
            onToggle={(fixers_enabled) => change({ fixers_enabled })}
          >
            <div className={FIELD_GRID_CLASS}>
              {system === "FIBROCIMENTO"
                ? numberField("fixers_un_sheet", "Por chapa (un)")
                : numberField("fixers_un_m2", "Por m² (un)")}
            </div>
          </FieldGroup>
        )}
      </section>

      <section className="space-y-3 rounded-md border border-[#E2E8F0] p-4">
        <h3 className="text-sm font-semibold text-[#0F172A]">Madeiramento (opcional)</h3>
        <FieldGroup
          label="Ripas"
          enabled={config.battens_enabled}
          onToggle={(battens_enabled) => change({ battens_enabled })}
        >
          <div className={FIELD_GRID_CLASS}>
            {numberField("batten_spacing_m", "Galga (m)")}
            {numberField("batten_bar_m", "Barra (m)")}
          </div>
        </FieldGroup>
        <FieldGroup
          label="Caibros"
          enabled={config.rafters_enabled}
          onToggle={(rafters_enabled) => change({ rafters_enabled })}
        >
          <div className={FIELD_GRID_CLASS}>
            {numberField("rafter_spacing_m", "Espaçamento (m)")}
            {numberField("rafter_bar_m", "Barra (m)")}
          </div>
        </FieldGroup>
        <FieldGroup
          label="Terças"
          enabled={config.purlins_enabled}
          onToggle={(purlins_enabled) => change({ purlins_enabled })}
        >
          <div className={FIELD_GRID_CLASS}>
            {numberField("purlin_spacing_m", "Espaçamento (m)")}
            {numberField("purlin_bar_m", "Barra (m)")}
          </div>
        </FieldGroup>
        {hasWood && (
          <div className={FIELD_GRID_CLASS}>
            {numberField("wood_loss_pct", "Perda da madeira (%)", config.wood_loss_pct ?? config.loss_pct)}
          </div>
        )}
      </section>

      <section className="space-y-3 rounded-md border border-[#E2E8F0] p-4">
        <h3 className="text-sm font-semibold text-[#0F172A]">Calhas e rufos (opcional)</h3>
        <FieldGroup
          label="Calhas"
          enabled={config.gutter_enabled}
          onToggle={(gutter_enabled) => change({ gutter_enabled })}
        >
          <div className={FIELD_GRID_CLASS}>{numberField("gutter_length_m", "Comprimento (m)")}</div>
          {suggestedGutter > 0 && (
            <p className="text-xs text-[#475569]">
              <button
                type="button"
                onClick={() => change({ gutter_length_m: round2(suggestedGutter) })}
                className={LINK_CLASS}
              >
                Somar os beirais: {formatNumber(suggestedGutter)} m
              </button>{" "}
              {waters === 4 ? "(contorno inteiro)" : "(um lado maior por água)"}
            </p>
          )}
        </FieldGroup>
        <FieldGroup
          label="Rufos"
          enabled={config.flashing_enabled}
          onToggle={(flashing_enabled) => change({ flashing_enabled })}
        >
          <div className={FIELD_GRID_CLASS}>{numberField("flashing_length_m", "Comprimento (m)")}</div>
        </FieldGroup>
        {(config.gutter_enabled || config.flashing_enabled) && (
          <div className={FIELD_GRID_CLASS}>
            {saleField("trim_sale")}
            {config.trim_sale === "BARRA" && numberField("trim_bar_m", "Barra (m)")}
            {numberField("trim_loss_pct", "Perda (%)", config.trim_loss_pct ?? config.loss_pct)}
          </div>
        )}
      </section>

      <p className="text-xs text-[#475569]">
        Consumos, sobreposições e espaçamentos são referências e variam por fabricante: confira a ficha técnica.
        As perdas da madeira e das calhas seguem a do telhado até serem editadas. O ajuste global da lista,
        quando ligado, substitui todas.
      </p>
    </div>
  );
}
