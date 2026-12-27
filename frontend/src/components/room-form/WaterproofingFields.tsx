import { WATERPROOFING_LIMITS as LIMITS } from "@/components/room-form/defaults";
import { FIELD_GRID_CLASS, FieldGroup, SelectField } from "@/components/room-form/FieldGroup";
import { ModuleSection, type ModuleFieldsProps } from "@/components/room-form/ModuleSection";
import { NumberField } from "@/components/room-form/NumberField";
import { formatNumber } from "@/lib/format";
import { WATERPROOFING_SYSTEMS } from "@/lib/waterproofing";
import type { Opening, SurfaceType, WaterproofingConfig } from "@/types/domain";

interface WaterproofingFieldsProps extends ModuleFieldsProps<WaterproofingConfig> {
  openings: Opening[];
  surfaceType: SurfaceType;
  /** O contrapiso de "Revestimento de Base" já está ligado neste cômodo. */
  hasScreed: boolean;
}

const PROTECTION_MIXES = { "1:3": "1:3", "1:4": "1:4" } as const;
const COATINGS = {
  ARGAMASSA_POLIMERICA: { key: "polymer", packageLabel: "Caixa (kg)" },
  MEMBRANA_ACRILICA: { key: "acrylic", packageLabel: "Balde (kg)" },
} as const;

type Group = "polymer" | "sheet" | "acrylic" | "protection";

export function WaterproofingFields({
  config,
  setConfig,
  openings,
  surfaceType,
  hasScreed,
}: WaterproofingFieldsProps) {
  const { system, sheet, protection } = config;
  const change = (changes: Partial<WaterproofingConfig>) => setConfig((p) => ({ ...p, ...changes }));
  const changeGroup = <K extends Group>(key: K, changes: Partial<WaterproofingConfig[K]>) =>
    setConfig((p) => ({ ...p, [key]: { ...p[key], ...changes } }));

  const coating = system === "MANTA_ASFALTICA" ? null : COATINGS[system];
  const hasDoors = openings.some((o) => o.kind === "porta");
  const doorsWidth = openings.reduce((sum, o) => sum + (o.kind === "porta" ? o.width_m * o.quantity : 0), 0);

  return (
    <ModuleSection title="F. Impermeabilização" config={config} setConfig={setConfig}>
      {surfaceType === "MURO" ? (
        <p className="border-t border-[#E2E8F0] pt-3 text-xs text-[#92400E]">
          Muro não tem piso: este módulo só calcula em ambientes.
        </p>
      ) : (
        <div className="space-y-3 pt-2 border-t border-[#E2E8F0]">
          <div className="space-y-3 rounded bg-[#F8FAFC] p-3">
            <div className={FIELD_GRID_CLASS}>
              <div className="col-span-2">
                <SelectField
                  id="waterproofing-system"
                  label="Sistema"
                  value={system}
                  options={WATERPROOFING_SYSTEMS}
                  onChange={(value) => change({ system: value })}
                />
              </div>
              {coating ? (
                <>
                  <NumberField
                    id="waterproofing-consumption"
                    label="Consumo (kg/m²)"
                    value={config[coating.key].consumption_kg_m2}
                    {...LIMITS.consumption_kg_m2}
                    onChange={(consumption_kg_m2) => changeGroup(coating.key, { consumption_kg_m2 })}
                    describedBy="waterproofing-hint"
                  />
                  <NumberField
                    id="waterproofing-package"
                    label={coating.packageLabel}
                    value={config[coating.key].package_kg}
                    {...LIMITS.package_kg}
                    onChange={(package_kg) => changeGroup(coating.key, { package_kg })}
                  />
                  <NumberField
                    id="waterproofing-loss"
                    label="Perda (%)"
                    value={config[coating.key].loss_pct}
                    {...LIMITS.loss_pct}
                    step="0.5"
                    onChange={(loss_pct) => changeGroup(coating.key, { loss_pct })}
                  />
                </>
              ) : (
                <>
                  <NumberField
                    id="waterproofing-roll"
                    label="Rolo (m²)"
                    value={sheet.roll_area_m2}
                    {...LIMITS.roll_area_m2}
                    onChange={(roll_area_m2) => changeGroup("sheet", { roll_area_m2 })}
                  />
                  <NumberField
                    id="waterproofing-overlap"
                    label="Sobreposição (%)"
                    value={sheet.overlap_pct}
                    {...LIMITS.overlap_pct}
                    step="0.5"
                    onChange={(overlap_pct) => changeGroup("sheet", { overlap_pct })}
                    describedBy="waterproofing-hint"
                  />
                  <NumberField
                    id="waterproofing-loss"
                    label="Perda (%)"
                    value={sheet.loss_pct}
                    {...LIMITS.loss_pct}
                    step="0.5"
                    onChange={(loss_pct) => changeGroup("sheet", { loss_pct })}
                  />
                </>
              )}
              <NumberField
                id="waterproofing-extra"
                label="Área extra (m²)"
                value={config.extra_area_m2}
                {...LIMITS.extra_area_m2}
                onChange={(extra_area_m2) => change({ extra_area_m2 })}
                describedBy="waterproofing-hint"
              />
            </div>
            <p id="waterproofing-hint" className="text-xs text-[#475569]">
              {coating
                ? "O consumo é a soma das demãos e varia por fabricante: confira a ficha técnica."
                : "O ajuste global da lista troca a perda, mas mantém a sobreposição. Rolo e sobreposição variam por fabricante: confira a ficha técnica."}{" "}
              O piso inteiro já é calculado; use a área extra para o que faltar, como as paredes do box.
            </p>
          </div>

          <FieldGroup
            label="Subida nas paredes"
            enabled={config.upturn_enabled}
            onToggle={(upturn_enabled) => change({ upturn_enabled })}
          >
            <div className={FIELD_GRID_CLASS}>
              <NumberField
                id="waterproofing-upturn"
                label="Altura (m)"
                value={config.upturn_height_m}
                {...LIMITS.upturn_height_m}
                onChange={(upturn_height_m) => change({ upturn_height_m })}
              />
              {!hasDoors && (
                <NumberField
                  id="waterproofing-doors"
                  label="Portas, total (m)"
                  value={config.doors_width_m}
                  {...LIMITS.doors_width_m}
                  onChange={(doors_width_m) => change({ doors_width_m })}
                  describedBy="waterproofing-upturn-hint"
                />
              )}
            </div>
            <p id="waterproofing-upturn-hint" className="text-xs text-[#475569]">
              {hasDoors
                ? `Perímetro menos ${formatNumber(doorsWidth)} m das portas da lista.`
                : config.doors_width_m
                  ? `Perímetro menos ${formatNumber(config.doors_width_m)} m de portas, informados aqui.`
                  : "Sem portas na lista, a subida usa o perímetro inteiro."}
            </p>
          </FieldGroup>

          {!coating && (
            <FieldGroup
              label="Primer asfáltico"
              enabled={sheet.primer}
              onToggle={(primer) => changeGroup("sheet", { primer })}
            >
              <div className={FIELD_GRID_CLASS}>
                <NumberField
                  id="waterproofing-primer"
                  label="Consumo (L/m²)"
                  value={sheet.primer_l_m2}
                  {...LIMITS.primer_l_m2}
                  onChange={(primer_l_m2) => changeGroup("sheet", { primer_l_m2 })}
                />
              </div>
              <p className="text-xs text-[#475569]">
                Comprado em latas de 18 L e galões de 3,6 L. Usa a perda da manta, sem a sobreposição.
              </p>
            </FieldGroup>
          )}

          <FieldGroup
            label="Tela de reforço"
            enabled={config.reinforcement_enabled}
            onToggle={(reinforcement_enabled) => change({ reinforcement_enabled })}
          >
            <div className={FIELD_GRID_CLASS}>
              <NumberField
                id="reinforcement-width"
                label="Largura da faixa (m)"
                value={config.reinforcement_width_m}
                {...LIMITS.reinforcement_width_m}
                onChange={(reinforcement_width_m) => change({ reinforcement_width_m })}
                describedBy="reinforcement-hint"
              />
              <NumberField
                id="reinforcement-extra"
                label="Ralos e cantos (m²)"
                value={config.reinforcement_extra_m2}
                {...LIMITS.reinforcement_extra_m2}
                onChange={(reinforcement_extra_m2) => change({ reinforcement_extra_m2 })}
                describedBy="reinforcement-hint"
              />
              <NumberField
                id="reinforcement-roll"
                label="Rolo da tela (m²)"
                value={config.reinforcement_roll_m2}
                {...LIMITS.reinforcement_roll_m2}
                onChange={(reinforcement_roll_m2) => change({ reinforcement_roll_m2 })}
                describedBy="reinforcement-hint"
              />
              <NumberField
                id="reinforcement-loss"
                label="Perda (%)"
                value={config.reinforcement_loss_pct}
                {...LIMITS.reinforcement_loss_pct}
                step="0.5"
                onChange={(reinforcement_loss_pct) => change({ reinforcement_loss_pct })}
              />
            </div>
            <p id="reinforcement-hint" className="text-xs text-[#475569]">
              Poliéster ou véu, em uma faixa no encontro do piso com as paredes, sem o vão das portas. Os valores são
              referências editáveis: o uso, a largura e o rolo dependem do sistema e do fabricante.
            </p>
          </FieldGroup>

          <FieldGroup
            label="Proteção mecânica sobre o piso"
            enabled={protection.enabled}
            onToggle={(enabled) => changeGroup("protection", { enabled })}
          >
            <div className={FIELD_GRID_CLASS}>
              <NumberField
                id="protection-thickness"
                label="Espessura (mm)"
                value={protection.thickness_mm}
                {...LIMITS.thickness_mm}
                step="0.5"
                onChange={(thickness_mm) => changeGroup("protection", { thickness_mm })}
                describedBy="protection-hint"
              />
              <SelectField
                id="protection-mix"
                label="Traço"
                value={protection.mix}
                options={PROTECTION_MIXES}
                onChange={(mix) => changeGroup("protection", { mix })}
              />
              <NumberField
                id="protection-loss"
                label="Perda (%)"
                value={protection.loss_pct}
                {...LIMITS.loss_pct}
                step="0.5"
                onChange={(loss_pct) => changeGroup("protection", { loss_pct })}
              />
            </div>
            <p id="protection-hint" className={`text-xs ${hasScreed ? "text-[#92400E]" : "text-[#475569]"}`}>
              {hasScreed
                ? "O contrapiso de “Revestimento de Base” está ligado neste cômodo. Se for a mesma camada, desligue um dos dois para não contar cimento e areia em dobro."
                : "Não ligue se esta camada já estiver contada como contrapiso em “Revestimento de Base”."}
            </p>
          </FieldGroup>
        </div>
      )}
    </ModuleSection>
  );
}
