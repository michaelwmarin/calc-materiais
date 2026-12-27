import { useState, type RefObject } from "react";
import { Plus, Trash } from "@phosphor-icons/react";
import { MAX_OPENINGS, newOpening, openingsArea } from "@/components/room-form/defaults";
import { NumberField } from "@/components/room-form/NumberField";
import {
  DOOR_TYPE_LABELS,
  doorChoices,
  doorStyle,
  openingPosition,
  positionProblem,
  WALL_LABELS,
  wallLength,
  wallsFor,
} from "@/lib/floorPlan";
import { formatNumber } from "@/lib/format";
import type {
  DoorSide,
  DoorSwing,
  DoorType,
  ExtrasConfig,
  Opening,
  OpeningKind,
  OpeningWall,
  SurfaceType,
} from "@/types/domain";

type OpeningsConfig = Pick<ExtrasConfig, "openings" | "openings_source">;

interface Walls {
  surfaceType: SurfaceType;
  widthM: number;
  lengthM: number;
}

interface PositionFieldsProps {
  id: string;
  opening: Opening;
  index: number;
  walls: Walls;
  onChange: (changes: Partial<Opening>) => void;
}

/** Parede e distância do canto, opcionais e só para a prévia 2D. */
function PositionFields({ id, opening, index, walls, onChange }: PositionFieldsProps) {
  const { surfaceType, widthM, lengthM } = walls;
  const isWall = surfaceType === "MURO";
  const { wall, offset_m: offset } = openingPosition(opening, surfaceType);
  const [text, setText] = useState(offset === null ? "" : String(offset));
  // Como no NumberField: guarda o que foi digitado, mas acompanha o valor que muda por fora
  const typed = text.trim() === "" ? null : Number(text);
  const shown = typed === offset ? text : offset === null ? "" : String(offset);
  const single = opening.quantity === 1;
  const problem = positionProblem(opening, index, surfaceType, widthM, lengthM);
  const corner = wall === "ESQUERDA" || wall === "DIREITA" ? "de cima" : "da esquerda";
  const hint = !single
    ? "Com quantidade maior que 1, a distância não se aplica: separe em linhas para posicionar cada um."
    : isWall
      ? "Distância do canto da esquerda. Só para a prévia 2D, não altera os cálculos."
      : wall
        ? `Distância do canto ${corner} da parede. Só para a prévia 2D, não altera os cálculos.`
        : "Parede e distância são só para a prévia 2D e não alteram os cálculos.";
  return (
    <div className="col-span-full grid grid-cols-2 items-end gap-2 border-t border-[#E2E8F0] pt-2">
      {!isWall && (
        <div className="min-w-0 space-y-1">
          <label htmlFor={`${id}-wall`} className="block text-xs font-medium text-[#475569]">
            Parede (opcional)
          </label>
          <select
            id={`${id}-wall`}
            value={wall ?? ""}
            onChange={(e) => {
              const next = (e.target.value || null) as OpeningWall | null;
              onChange({ wall: next, offset_m: next ? (opening.offset_m ?? null) : null });
            }}
            className="w-full rounded-md border border-[#CBD5E1] bg-white px-2.5 py-1.5 text-sm"
          >
            <option value="">Automática</option>
            {wallsFor(surfaceType).map((option) => {
              const side = option === "SUPERIOR" || option === "INFERIOR" ? "largura" : "comprimento";
              const name = WALL_LABELS[option];
              return (
                <option key={option} value={option}>
                  {`${name[0].toUpperCase()}${name.slice(1)} (${side}, ${formatNumber(wallLength(option, widthM, lengthM))} m)`}
                </option>
              );
            })}
          </select>
        </div>
      )}
      <div className="min-w-0 space-y-1">
        <label htmlFor={`${id}-offset`} className="block text-xs font-medium text-[#475569]">
          Distância (m)
        </label>
        <input
          id={`${id}-offset`}
          type="number"
          min={0}
          max={500}
          step="0.01"
          placeholder="Opcional"
          disabled={!single || (!isWall && !wall)}
          value={shown}
          onChange={(e) => {
            setText(e.target.value);
            const next = e.target.value === "" ? null : Number(e.target.value);
            onChange(isWall ? { wall: next === null ? null : "FRONTAL", offset_m: next } : { offset_m: next });
          }}
          aria-describedby={`${id}-position-hint`}
          className="w-full rounded-md border border-[#CBD5E1] bg-white px-2.5 py-1.5 text-sm font-mono-metric disabled:bg-[#F1F5F9]"
        />
      </div>
      <p
        id={`${id}-position-hint`}
        className={`col-span-full text-[11px] ${problem ? "font-semibold text-[#B91C1C]" : "text-[#475569]"}`}
      >
        {problem ?? hint}
      </p>
    </div>
  );
}

interface DoorFieldsProps {
  id: string;
  opening: Opening;
  surfaceType: SurfaceType;
  onChange: (changes: Partial<Opening>) => void;
}

/** Tipo da porta, lado e sentido da abertura, só para a prévia 2D. */
function DoorFields({ id, opening, surfaceType, onChange }: DoorFieldsProps) {
  const { type, side, swing, twoLeaves } = doorStyle(opening);
  const choices = doorChoices(opening, surfaceType);
  const { wall } = openingPosition(opening, surfaceType);
  const sliding = type === "CORRER";
  const [start, end] = !wall
    ? ["Esquerda ou cima", "Direita ou baixo"]
    : wall === "ESQUERDA" || wall === "DIREITA"
      ? ["Cima", "Baixo"]
      : ["Esquerda", "Direita"];
  const selectClass = "w-full rounded-md border border-[#CBD5E1] bg-white px-2 py-1.5 text-sm";
  const labelClass = "block text-xs font-medium text-[#475569]";
  return (
    <div className="col-span-full grid grid-cols-2 items-end gap-2 border-t border-[#E2E8F0] pt-2 sm:grid-cols-3">
      <div className="col-span-2 min-w-0 space-y-1 sm:col-span-1">
        <label htmlFor={`${id}-door-type`} className={labelClass}>
          Tipo de porta
        </label>
        <select
          id={`${id}-door-type`}
          value={type}
          onChange={(e) => onChange({ door_type: e.target.value as DoorType })}
          className={selectClass}
        >
          {(Object.keys(DOOR_TYPE_LABELS) as DoorType[]).map((option) => {
            const label = DOOR_TYPE_LABELS[option];
            return (
              <option key={option} value={option}>
                {`${label[0].toUpperCase()}${label.slice(1)}`}
              </option>
            );
          })}
        </select>
      </div>
      {choices.side && (
        <div className="min-w-0 space-y-1">
          <label htmlFor={`${id}-door-side`} className={labelClass}>
            {sliding ? "Corre para" : "Dobradiças"}
          </label>
          <select
            id={`${id}-door-side`}
            value={side}
            onChange={(e) => onChange({ door_side: e.target.value as DoorSide })}
            className={selectClass}
          >
            <option value="INICIO">{start}</option>
            <option value="FIM">{end}</option>
          </select>
        </div>
      )}
      {choices.swing && (
        <div className="min-w-0 space-y-1">
          <label htmlFor={`${id}-door-swing`} className={labelClass}>
            {sliding ? "Lado da parede" : "Abre para"}
          </label>
          <select
            id={`${id}-door-swing`}
            value={swing}
            onChange={(e) => onChange({ door_swing: e.target.value as DoorSwing })}
            className={selectClass}
          >
            <option value="DENTRO">{sliding ? "Por dentro" : "Dentro"}</option>
            <option value="FORA">{sliding ? "Por fora" : "Fora"}</option>
          </select>
        </div>
      )}
      {sliding && twoLeaves && (
        <p className="col-span-full text-[11px] text-[#475569]">
          Acima de 1,20 m, a porta de correr é desenhada com duas folhas dentro do vão.
        </p>
      )}
    </div>
  );
}

interface OpeningsFieldsProps {
  extras: OpeningsConfig;
  /** Área digitada no campo de desconto, usada quando a lista não vale. */
  manualArea: string;
  walls: Walls;
  /** Para abrir o formulário já nesta seção. */
  sectionRef: RefObject<HTMLFieldSetElement | null>;
  onChange: (changes: Partial<OpeningsConfig>) => void;
}

/** Lista opcional de portas e janelas, e de onde sai a área descontada das paredes. */
export function OpeningsFields({ extras, manualArea, walls, sectionRef, onChange }: OpeningsFieldsProps) {
  const { openings, openings_source: source } = extras;
  const full = openings.length >= MAX_OPENINGS;
  const area = formatNumber(openingsArea(openings));

  const add = (kind: OpeningKind) => onChange({ openings: [...openings, newOpening(kind)] });
  const change = (index: number, changes: Partial<Opening>) =>
    onChange({ openings: openings.map((o, i) => (i === index ? { ...o, ...changes } : o)) });

  return (
    <fieldset ref={sectionRef} className="min-w-0 scroll-mt-4 space-y-3 rounded-md border border-[#E2E8F0] bg-[#F8FAFC] p-4">
      <legend className="sr-only">Portas e janelas</legend>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="min-w-0">
          <div className="text-sm font-semibold text-[#0F172A]">Portas e janelas (opcional)</div>
          <p className="text-xs text-[#475569]">
            {openings.length === 0
              ? "Liste os vãos para somar a área e calcular rodapés, soleiras, peitoris e a subida da impermeabilização."
              : `Área da lista: ${area} m²`}
          </p>
        </div>
        <div className="flex gap-2">
          {(["porta", "janela"] as const).map((kind) => (
            <button
              key={kind}
              type="button"
              disabled={full}
              onClick={() => add(kind)}
              className="inline-flex items-center gap-1 rounded-md border border-[#CBD5E1] bg-white px-3 py-1.5 text-xs font-semibold text-[#0F172A] hover:bg-[#F1F5F9] disabled:opacity-60 cursor-pointer"
            >
              <Plus size={14} />
              {kind === "porta" ? "Porta" : "Janela"}
            </button>
          ))}
        </div>
      </div>

      {openings.length > 0 && (
        <>
          <ul className="space-y-3">
            {openings.map((opening, index) => {
              const id = `opening-${index}`;
              const name = `${opening.kind === "porta" ? "porta" : "janela"} ${index + 1}`;
              return (
                <li
                  key={index}
                  className="grid grid-cols-2 items-end gap-2 rounded-md border border-[#E2E8F0] bg-white p-3 sm:grid-cols-[1fr_1fr_1fr_0.8fr_1.6fr_auto]"
                >
                  <div className="min-w-0 space-y-1">
                    <label htmlFor={`${id}-kind`} className="block text-xs font-medium text-[#475569]">
                      Tipo
                    </label>
                    <select
                      id={`${id}-kind`}
                      value={opening.kind}
                      onChange={(e) => change(index, { kind: e.target.value as OpeningKind })}
                      className="w-full rounded-md border border-[#CBD5E1] bg-white px-2 py-1.5 text-sm"
                    >
                      <option value="porta">Porta</option>
                      <option value="janela">Janela</option>
                    </select>
                  </div>
                  <NumberField
                    id={`${id}-width`}
                    label="Largura (m)"
                    value={opening.width_m}
                    min={0.01}
                    max={20}
                    onChange={(width_m) => change(index, { width_m })}
                  />
                  <NumberField
                    id={`${id}-height`}
                    label="Altura (m)"
                    value={opening.height_m}
                    min={0.01}
                    max={10}
                    onChange={(height_m) => change(index, { height_m })}
                  />
                  <NumberField
                    id={`${id}-quantity`}
                    label="Qtd."
                    value={opening.quantity}
                    min={1}
                    max={50}
                    step="1"
                    onChange={(quantity) => change(index, { quantity })}
                  />
                  <div className="min-w-0 space-y-1">
                    <label htmlFor={`${id}-label`} className="block text-xs font-medium text-[#475569]">
                      Descrição
                    </label>
                    <input
                      id={`${id}-label`}
                      type="text"
                      maxLength={60}
                      value={opening.label}
                      onChange={(e) => change(index, { label: e.target.value })}
                      placeholder="Opcional"
                      className="w-full rounded-md border border-[#CBD5E1] bg-white px-2.5 py-1.5 text-sm"
                    />
                  </div>
                  <button
                    type="button"
                    onClick={() => onChange({ openings: openings.filter((_, i) => i !== index) })}
                    aria-label={`Remover ${name}`}
                    className="inline-flex h-[34px] items-center justify-center rounded-md border border-[#FECACA] px-2.5 text-[#B91C1C] hover:bg-[#FEF2F2] cursor-pointer"
                  >
                    <Trash size={16} />
                  </button>
                  {opening.kind === "porta" && (
                    <DoorFields
                      id={id}
                      opening={opening}
                      surfaceType={walls.surfaceType}
                      onChange={(changes) => change(index, changes)}
                    />
                  )}
                  <PositionFields
                    id={id}
                    opening={opening}
                    index={index}
                    walls={walls}
                    onChange={(changes) => change(index, changes)}
                  />
                </li>
              );
            })}
          </ul>
          {full && <p className="text-xs text-[#475569]">Limite de {MAX_OPENINGS} linhas por cômodo.</p>}
          <label className="flex items-start gap-2 text-sm text-[#0F172A] cursor-pointer">
            <input
              id="openings-source"
              type="checkbox"
              checked={source === "LISTA"}
              onChange={(e) => onChange({ openings_source: e.target.checked ? "LISTA" : "MANUAL" })}
              className="mt-0.5 h-4 w-4 shrink-0 accent-[#C2410C]"
            />
            <span className="min-w-0">
              Usar a área da lista no desconto de vãos
              <span className="block text-xs text-[#475569]">
                {source === "LISTA"
                  ? `Desconta ${area} m². O valor manual (${formatNumber(Number(manualArea) || 0)} m²) fica guardado e não é somado.`
                  : `Desconta o valor manual (${formatNumber(Number(manualArea) || 0)} m²). A lista serve só para rodapés, soleiras e peitoris.`}
              </span>
            </span>
          </label>
        </>
      )}
    </fieldset>
  );
}
