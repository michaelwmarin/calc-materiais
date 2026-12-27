import { DRYWALL_LIMITS as LIMITS } from "@/components/room-form/defaults";
import { FIELD_GRID_CLASS, FieldGroup, SelectField } from "@/components/room-form/FieldGroup";
import { InsulationFields } from "@/components/room-form/InsulationFields";
import { ModuleSection, type ModuleFieldsProps } from "@/components/room-form/ModuleSection";
import { NumberField } from "@/components/room-form/NumberField";
import { BOARD_SIZES, BOARD_TYPES, PERIMETER_PROFILES } from "@/lib/drywall";
import type { DrywallCeilingConfig, SurfaceType } from "@/types/domain";

interface DrywallCeilingFieldsProps extends ModuleFieldsProps<DrywallCeilingConfig> {
  surfaceType: SurfaceType;
}

export function DrywallCeilingFields({ config, setConfig, surfaceType }: DrywallCeilingFieldsProps) {
  const change = (changes: Partial<DrywallCeilingConfig>) => setConfig((p) => ({ ...p, ...changes }));
  const numberField = (key: keyof typeof LIMITS, label: string) => (
    <NumberField
      id={`drywall-${key.replaceAll("_", "-")}`}
      label={label}
      value={config[key]}
      {...LIMITS[key]}
      onChange={(value) => change({ [key]: value })}
    />
  );

  return (
    <ModuleSection title="G. Forro de Drywall" config={config} setConfig={setConfig}>
      {surfaceType === "MURO" ? (
        <p className="border-t border-[#E2E8F0] pt-3 text-xs text-[#92400E]">
          Muro não tem teto: este módulo só calcula em ambientes.
        </p>
      ) : (
        <div className="space-y-3 pt-2 border-t border-[#E2E8F0]">
          <div className="space-y-3 rounded bg-[#F8FAFC] p-3">
            <div className={FIELD_GRID_CLASS}>
              <div className="col-span-2">
                <SelectField
                  id="drywall-board-type"
                  label="Tipo de chapa"
                  value={config.board_type}
                  options={BOARD_TYPES}
                  onChange={(board_type) => change({ board_type })}
                />
              </div>
              <div className="col-span-2">
                <SelectField
                  id="drywall-board-size"
                  label="Tamanho da chapa"
                  value={config.board_size}
                  options={BOARD_SIZES}
                  onChange={(board_size) => change({ board_size })}
                />
              </div>
              <SelectField
                id="drywall-perimeter-profile"
                label="Perfil do contorno"
                value={config.perimeter_profile}
                options={PERIMETER_PROFILES}
                onChange={(perimeter_profile) => change({ perimeter_profile })}
              />
              {numberField("perimeter_bar_m", "Barra contorno (m)")}
              {numberField("loss_pct", "Perda (%)")}
            </div>
            <p className="text-xs text-[#475569]">
              Usa a área do teto e o perímetro inteiro. A perda vale para todos os itens do forro; o ajuste
              global da lista, quando ligado, substitui esta perda, sem somar as duas.
            </p>
          </div>

          <FieldGroup
            label="Acabamento das juntas (fita e massa)"
            enabled={config.finishing}
            onToggle={(finishing) => change({ finishing })}
          >
            <div className={FIELD_GRID_CLASS}>
              {numberField("tape_m_m2", "Fita (m/m²)")}
              {numberField("tape_roll_m", "Rolo de fita (m)")}
              {numberField("compound_kg_m2", "Massa (kg/m²)")}
              {numberField("compound_pail_kg", "Balde (kg)")}
            </div>
          </FieldGroup>

          <details
            className="rounded bg-[#F8FAFC] p-3"
            // Um valor inválido em campo recolhido impediria de salvar sem mostrar o motivo
            onInvalidCapture={(e) => {
              e.currentTarget.open = true;
            }}
          >
            <summary className="cursor-pointer text-xs font-semibold text-[#0F172A]">
              Coeficientes da estrutura
            </summary>
            <div className={`${FIELD_GRID_CLASS} mt-3`}>
              {numberField("f530_m_m2", "F530 (m/m²)")}
              {numberField("f530_bar_m", "Barra F530 (m)")}
              {numberField("hangers_un_m2", "Tirantes (un/m²)")}
              {numberField("screws_un_m2", "GN25 (un/m²)")}
            </div>
          </details>

          <div className="space-y-1">
            <p className="text-xs font-semibold text-[#0F172A]">Acessórios (opcionais)</p>
            <div className="divide-y divide-[#E2E8F0] rounded bg-[#F8FAFC]">
              <FieldGroup
                label="União F530 (emenda das barras)"
                enabled={config.joiners_enabled}
                onToggle={(joiners_enabled) => change({ joiners_enabled })}
              >
                <div className={FIELD_GRID_CLASS}>{numberField("joiners_un_bar", "Uniões por barra")}</div>
              </FieldGroup>
              <FieldGroup
                label="Parafuso metal-metal"
                enabled={config.metal_screws_enabled}
                onToggle={(metal_screws_enabled) => change({ metal_screws_enabled })}
              >
                <div className={FIELD_GRID_CLASS}>{numberField("metal_screws_un_m2", "Unidades por m²")}</div>
              </FieldGroup>
              <FieldGroup
                label="Bucha ou pino de fixação na laje"
                enabled={config.anchors_enabled}
                onToggle={(anchors_enabled) => change({ anchors_enabled })}
              >
                <div className={FIELD_GRID_CLASS}>{numberField("anchors_un_hanger", "Un. por tirante")}</div>
              </FieldGroup>
              <InsulationFields
                idPrefix="drywall"
                config={config}
                onChange={change}
              />
            </div>
          </div>

          <p className="text-xs text-[#475569]">
            Os consumos são referências e variam por fabricante e espaçamento: confira a ficha técnica. A fixação
            do perfil de contorno nas paredes não entra nesta estimativa.
          </p>
        </div>
      )}
    </ModuleSection>
  );
}
