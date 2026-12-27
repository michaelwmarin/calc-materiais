import { DRYWALL_WALL_LIMITS as LIMITS } from "@/components/room-form/defaults";
import { FIELD_GRID_CLASS, FieldGroup, SelectField } from "@/components/room-form/FieldGroup";
import { InsulationFields } from "@/components/room-form/InsulationFields";
import { ModuleSection, type ModuleFieldsProps } from "@/components/room-form/ModuleSection";
import { NumberField } from "@/components/room-form/NumberField";
import { BOARD_SIZES, BOARD_TYPES, PROFILES, TAPES, WALL_SOURCES } from "@/lib/drywall";
import type { DrywallWallConfig, SurfaceType } from "@/types/domain";

interface DrywallWallFieldsProps extends ModuleFieldsProps<DrywallWallConfig> {
  surfaceType: SurfaceType;
  /** Módulos ligados que cobrem as mesmas paredes, como a alvenaria. */
  wetModules: string[];
  onTurnOffWetModules: () => void;
}

const FACES = { "1": "1 chapa", "2": "2 chapas" };

export function DrywallWallFields({
  config,
  setConfig,
  surfaceType,
  wetModules,
  onTurnOffWetModules,
}: DrywallWallFieldsProps) {
  const change = (changes: Partial<DrywallWallConfig>) => setConfig((p) => ({ ...p, ...changes }));
  const numberField = (key: keyof typeof LIMITS, label: string) => (
    <NumberField
      id={`drywall-wall-${key.replaceAll("_", "-")}`}
      label={label}
      value={config[key]}
      {...LIMITS[key]}
      onChange={(value) => change({ [key]: value })}
    />
  );
  const isManual = config.source === "MANUAL";

  return (
    <ModuleSection title="H. Parede de Drywall" config={config} setConfig={setConfig}>
      <div className="space-y-3 pt-2 border-t border-[#E2E8F0]">
        <div className="space-y-3 rounded bg-[#F8FAFC] p-3">
          <SelectField
            id="drywall-wall-source"
            label="Medida da parede"
            value={config.source}
            options={WALL_SOURCES[surfaceType]}
            onChange={(source) => change({ source })}
          />
          {isManual && (
            <div className={FIELD_GRID_CLASS}>
              {numberField("manual_length_m", "Extensão (m)")}
              {numberField("manual_height_m", "Altura (m)")}
              {numberField("manual_openings_m2", "Vãos (m²)")}
            </div>
          )}
          {!isManual && wetModules.length > 0 && (
            <div className="space-y-2 rounded-md border border-[#FDE68A] bg-[#FFFBEB] p-3 text-xs text-[#92400E]">
              <p>
                <strong>Material em dobro:</strong> as mesmas paredes já calculam {wetModules.join(", ")}. Desligue o
                que não for usar ou informe só o trecho de drywall.
              </p>
              <button
                type="button"
                onClick={onTurnOffWetModules}
                className="rounded-md border border-[#D97706] bg-white px-3 py-1.5 font-semibold hover:bg-[#FEF3C7] cursor-pointer"
              >
                Desligar {wetModules.join(", ")}
              </button>
            </div>
          )}
          <div className={FIELD_GRID_CLASS}>
            <div className="col-span-2">
              <SelectField
                id="drywall-wall-board-type"
                label="Tipo de chapa"
                value={config.board_type}
                options={BOARD_TYPES}
                onChange={(board_type) => change({ board_type })}
              />
            </div>
            <div className="col-span-2">
              <SelectField
                id="drywall-wall-board-size"
                label="Tamanho da chapa"
                value={config.board_size}
                options={BOARD_SIZES}
                onChange={(board_size) => change({ board_size })}
              />
            </div>
            <SelectField
              id="drywall-wall-boards-per-face"
              label="Chapas por face"
              value={config.boards_per_face === 2 ? "2" : "1"}
              options={FACES}
              onChange={(count) => change({ boards_per_face: Number(count) })}
            />
            {numberField("stud_spacing_cm", "Montantes a cada (cm)")}
            <SelectField
              id="drywall-wall-profile-mm"
              label="Perfil"
              value={config.profile_mm}
              options={PROFILES}
              onChange={(profile_mm) => change({ profile_mm })}
            />
            {numberField("loss_pct", "Perda (%)")}
          </div>
          <p className="text-xs text-[#475569]">
            Chapas nas duas faces. O usual é montante a cada 60 cm, ou 40 cm para mais rigidez. O perfil só
            identifica o produto. Os vãos descontam chapas, juntas e lã, mas não guias e montantes, por causa dos
            reforços. O ajuste global da lista, quando ligado, substitui esta perda.
          </p>
        </div>

        <FieldGroup
          label="Acabamento das juntas (fita e massa)"
          enabled={config.finishing}
          onToggle={(finishing) => change({ finishing })}
        >
          <div className={FIELD_GRID_CLASS}>
            <SelectField
              id="drywall-wall-tape-type"
              label="Fita"
              value={config.tape_type}
              options={TAPES}
              onChange={(tape_type) => change({ tape_type })}
            />
            {numberField("tape_m_m2", "Fita (m/m² por face)")}
            {numberField("tape_roll_m", "Rolo de fita (m)")}
            {numberField("compound_kg_m2", "Massa (kg/m² por face)")}
            {numberField("compound_pail_kg", "Balde (kg)")}
          </div>
        </FieldGroup>

        <InsulationFields idPrefix="drywall-wall" config={config} onChange={change} />

        <details
          className="rounded bg-[#F8FAFC] p-3"
          // Um valor inválido em campo recolhido impediria de salvar sem mostrar o motivo
          onInvalidCapture={(e) => {
            e.currentTarget.open = true;
          }}
        >
          <summary className="cursor-pointer text-xs font-semibold text-[#0F172A]">Barras e parafusos</summary>
          <div className={`${FIELD_GRID_CLASS} mt-3`}>
            {numberField("profile_bar_m", "Barra (m)")}
            {numberField("screws_un_m", "GN25 (un/m por face)")}
            {numberField("metal_screws_un_m2", "Metal-metal (un/m²)")}
          </div>
          <p className="mt-3 text-xs text-[#475569]">
            Os montantes são somados em metros. Se a altura deixar sobras que não servem em outro lugar, como
            2,40 m em barras de 3 m, aumente a perda ou compre uma barra por montante.
          </p>
        </details>

        <p className="text-xs text-[#475569]">
          Estimativa com consumos de referência: não substitui o projeto executivo, estrutural ou acústico. Não
          entram a fixação das guias no piso e no teto, a banda acústica, as cantoneiras e os reforços para portas
          e cargas.
        </p>
      </div>
    </ModuleSection>
  );
}
