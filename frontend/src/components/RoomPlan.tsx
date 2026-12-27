import { useId, useMemo, useState } from "react";
import { CaretDown, CaretUp, Ruler, WarningCircle } from "@phosphor-icons/react";
import {
  buildFloorPlan,
  formatMeters,
  WALL_THICKNESS,
  type FloorPlan,
  type PlacedOpening,
  type PlanInput,
} from "@/lib/floorPlan";
import type { RoomItem } from "@/types/domain";

const WALL = "#334155";
const DOOR = "#C2410C";
const WINDOW = "#0F766E";
const CONFLICT = "#B91C1C";
const TILE_SIZE = 18;

interface RoomPlanProps {
  name: string;
  input: PlanInput;
  /** Atalho para a lista de vãos, onde ela ainda não está à vista. */
  onAddOpenings?: () => void;
}

function OpeningShape({ opening, view }: { opening: PlacedOpening; view: FloorPlan["view"] }) {
  const { x, y, w, h, kind, conflict } = opening;
  const color = conflict ? CONFLICT : kind === "porta" ? DOOR : WINDOW;
  const front = view === "FRONTAL";
  const horizontal = w >= h;
  return (
    <g data-kind={kind} data-illustrative={opening.illustrative} data-conflict={conflict} stroke={color} fill="none">
      <title>{opening.description}</title>
      <rect
        x={x}
        y={y}
        width={w}
        height={h}
        fill={conflict ? "#FEE2E2" : front && kind === "janela" ? "#CCFBF1" : "#FFFFFF"}
        strokeWidth={kind === "janela" || front || conflict ? 1.2 : 0}
      />
      {kind === "janela" && !front && (
        <path d={horizontal ? `M${x} ${y + h / 2}h${w}` : `M${x + w / 2} ${y}v${h}`} strokeWidth={1.2} />
      )}
    </g>
  );
}

function DoorLines({ openings, clipped }: { openings: PlacedOpening[]; clipped: boolean }) {
  return (
    <g fill="none" strokeWidth={1.4} pointerEvents="none">
      {openings.flatMap(({ key, leaves, conflict }) =>
        leaves
          .filter((leaf) => leaf.clipped === clipped)
          .map((leaf, index) => (
            <path
              key={`${key}-${index}`}
              data-leaf=""
              d={leaf.d}
              stroke={conflict ? CONFLICT : DOOR}
              strokeDasharray={leaf.dashed ? "3 3" : undefined}
            />
          )),
      )}
    </g>
  );
}

/** Linha de cota acima ou à esquerda do desenho, com o texto fora dela. */
function Dimensions({ plan }: { plan: FloorPlan }) {
  const { x, y, w, h } = plan.face;
  const gapTop = WALL_THICKNESS + 7 + plan.outside.top;
  const gapLeft = WALL_THICKNESS + 7 + plan.outside.left;
  const left = x - gapLeft - 7;
  const middle = y + h / 2;
  return (
    <g stroke="#94A3B8" strokeWidth={1}>
      <path d={`M${x} ${y - gapTop}h${w}M${x} ${y - gapTop - 3}v6M${x + w} ${y - gapTop - 3}v6`} />
      <path d={`M${x - gapLeft} ${y}v${h}M${x - gapLeft - 3} ${y}h6M${x - gapLeft - 3} ${y + h}h6`} />
      <g fill="#0F172A" stroke="none" fontSize={13} fontWeight={600} textAnchor="middle">
        <text data-dimension="horizontal" x={x + w / 2} y={y - gapTop - 7}>
          {formatMeters(plan.horizontalM)} m
        </text>
        <text data-dimension="vertical" x={left} y={middle} transform={`rotate(-90 ${left} ${middle})`}>
          {formatMeters(plan.verticalM)} m
        </text>
      </g>
    </g>
  );
}

function PlanDrawing({ name, plan }: { name: string; plan: FloorPlan }) {
  const id = useId().replace(/\W/g, "");
  const { face, tilePattern } = plan;
  const front = plan.view === "FRONTAL";
  const count = (kind: PlacedOpening["kind"]) => plan.openings.filter((o) => o.kind === kind).length;
  const label =
    `${front ? "Vista frontal esquemática" : "Planta baixa esquemática"} de ${name || "novo cômodo"}: ` +
    `${formatMeters(plan.horizontalM)} × ${formatMeters(plan.verticalM)} m, ` +
    `portas: ${count("porta")}, janelas: ${count("janela")}`;
  return (
    <svg
      role="img"
      aria-label={label}
      data-view={plan.view}
      viewBox={`0 0 ${plan.viewWidth} ${plan.viewHeight.toFixed(1)}`}
      className="mx-auto block h-auto w-full max-w-[440px]"
    >
      <defs>
        {tilePattern && (
          <pattern
            id={`${id}-tiles`}
            data-pattern={tilePattern}
            width={TILE_SIZE}
            height={TILE_SIZE}
            patternUnits="userSpaceOnUse"
            patternTransform={tilePattern === "DIAGONAL" ? "rotate(45)" : undefined}
          >
            <path d={`M${TILE_SIZE} 0H0V${TILE_SIZE}`} fill="none" stroke="#CBD5E1" strokeWidth={1} />
          </pattern>
        )}
        <clipPath id={`${id}-face`}>
          <rect x={face.x} y={face.y} width={face.w} height={face.h} />
        </clipPath>
      </defs>

      <rect
        x={face.x - (front ? 0 : WALL_THICKNESS / 2)}
        y={face.y - (front ? 0 : WALL_THICKNESS / 2)}
        width={face.w + (front ? 0 : WALL_THICKNESS)}
        height={face.h + (front ? 0 : WALL_THICKNESS)}
        fill={front ? "#E2E8F0" : "#FFFFFF"}
        stroke={WALL}
        strokeWidth={front ? 1.5 : WALL_THICKNESS}
      />
      {tilePattern && (
        <rect x={face.x} y={face.y} width={face.w} height={face.h} fill={`url(#${id}-tiles)`} />
      )}
      {front && (
        <path
          d={`M${face.x - 10} ${face.y + face.h}h${face.w + 20}`}
          stroke={WALL}
          strokeWidth={3}
        />
      )}
      {plan.openings.map((opening) => (
        <OpeningShape key={opening.key} opening={opening} view={plan.view} />
      ))}
      {/* O arco de uma porta larga não atravessa a parede oposta de um corredor */}
      <g clipPath={`url(#${id}-face)`}>
        <DoorLines openings={plan.openings} clipped />
      </g>
      <DoorLines openings={plan.openings} clipped={false} />
      {plan.showAreaLabel && (
        <g textAnchor="middle">
          <rect
            x={face.x + face.w / 2 - 39}
            y={face.y + face.h / 2 - 12}
            width={78}
            height={24}
            rx={4}
            fill="#FFFFFF"
            fillOpacity={0.9}
          />
          <text x={face.x + face.w / 2} y={face.y + face.h / 2 + 5} fontSize={13} fontWeight={600} fill="#0F172A">
            {formatMeters(plan.floorAreaM2)} m²
          </text>
        </g>
      )}
      <Dimensions plan={plan} />
    </svg>
  );
}

function Legend({ plan }: { plan: FloorPlan }) {
  const has = (kind: PlacedOpening["kind"]) => plan.openings.some((o) => o.kind === kind);
  const items = [
    { label: plan.view === "FRONTAL" ? "Muro" : "Paredes", color: WALL, show: true },
    { label: "Portas", color: DOOR, show: has("porta") },
    { label: "Janelas", color: WINDOW, show: has("janela") },
  ];
  return (
    <ul className="flex flex-wrap items-center justify-center gap-x-4 gap-y-1 text-xs text-[#475569]">
      {items
        .filter((item) => item.show)
        .map(({ label, color }) => (
          <li key={label} className="inline-flex items-center gap-1.5">
            <span aria-hidden className="h-1.5 w-4 rounded-sm" style={{ backgroundColor: color }} />
            {label}
          </li>
        ))}
      {plan.tilePattern && (
        <li>Paginação {plan.tilePattern === "DIAGONAL" ? "diagonal" : "reta"} (textura ilustrativa)</li>
      )}
    </ul>
  );
}

function Areas({ plan }: { plan: FloorPlan }) {
  const items = [
    ...(plan.view === "PLANTA" ? [{ label: "Piso", value: plan.floorAreaM2 }] : []),
    { label: plan.view === "PLANTA" ? "Paredes (bruta)" : "Área bruta", value: plan.grossWallAreaM2 },
    { label: "Vãos descontados", value: plan.openingsAreaM2 },
    { label: plan.view === "PLANTA" ? "Paredes (líquida)" : "Área líquida", value: plan.netWallAreaM2 },
  ];
  return (
    <dl className="grid grid-cols-2 gap-x-3 gap-y-1.5 text-xs sm:flex sm:flex-wrap sm:justify-center sm:gap-x-6">
      {items.map(({ label, value }) => (
        <div key={label}>
          <dt className="text-[#475569]">{label}</dt>
          <dd className="font-mono-metric font-semibold text-[#0F172A]">{formatMeters(value)} m²</dd>
        </div>
      ))}
    </dl>
  );
}

/** Prévia 2D de um cômodo ou muro, desenhada só com o que está na tela. */
export function RoomPlan({ name, input, onAddOpenings }: RoomPlanProps) {
  const plan = useMemo(() => buildFloorPlan(input), [input]);
  if (!plan) {
    return (
      <p className="text-xs text-[#475569]">
        Informe {input.surfaceType === "MURO" ? "a extensão e a altura" : "a largura e o comprimento"} para ver a
        prévia.
      </p>
    );
  }
  const windows = plan.openings.some((o) => o.kind === "janela");
  return (
    <div className="space-y-3">
      <PlanDrawing name={name} plan={plan} />
      <Legend plan={plan} />
      <Areas plan={plan} />
      {plan.issues.length > 0 && (
        <ul
          data-plan-issues=""
          className="space-y-1 rounded-md border border-[#FECACA] bg-[#FEF2F2] px-3 py-2 text-xs text-[#B91C1C]"
        >
          {plan.issues.map((issue, index) => (
            <li key={index}>{issue}</li>
          ))}
        </ul>
      )}
      {plan.unplacedOpeningsAreaM2 > 0 && (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-[#FDE68A] bg-[#FFFBEB] px-3 py-2 text-xs text-[#92400E]">
          <span>vãos: {formatMeters(plan.unplacedOpeningsAreaM2)} m², sem posição</span>
          {onAddOpenings && (
            <button
              type="button"
              onClick={onAddOpenings}
              className="rounded-md border border-[#CBD5E1] bg-white px-2.5 py-1 font-semibold text-[#0F172A] hover:bg-[#F1F5F9] cursor-pointer"
            >
              Cadastrar vãos
            </button>
          )}
        </div>
      )}
      {plan.hasIllustrativePositions && (
        <p className="flex items-start gap-1.5 text-xs text-[#92400E]">
          <WarningCircle size={16} className="shrink-0" />
          <span>
            <strong>Posição ilustrativa:</strong> há vão sem parede ou distância informada.
          </span>
        </p>
      )}
      <p className="text-center text-[11px] text-[#475569]">
        <strong>Esquemático — sem escala.</strong> Não substitui o projeto arquitetônico.
        {plan.distorted && " O lado menor foi ampliado para aparecer."}
        {plan.view === "FRONTAL" && windows && " A altura das janelas é ilustrativa."}
      </p>
    </div>
  );
}

function inputFromRoom(room: RoomItem): PlanInput {
  const tiling = room.tiling_config;
  return {
    surfaceType: room.surface_type,
    widthM: room.width_m,
    lengthM: room.length_m,
    heightM: room.ceiling_height_m,
    openings: room.extras_config?.openings ?? [],
    openingsSource: room.extras_config?.openings_source ?? "LISTA",
    manualAreaM2: room.openings_area_m2,
    tilePattern: tiling?.enabled && tiling.floor_enabled ? tiling.laying_pattern : null,
  };
}

/** Prévia no cartão do cômodo: começa recolhida, e só então é desenhada. */
export function RoomPlanToggle({ room, onAddOpenings }: { room: RoomItem; onAddOpenings: () => void }) {
  const [open, setOpen] = useState(false);
  const id = useId();
  const input = useMemo(() => inputFromRoom(room), [room]);
  const Caret = open ? CaretUp : CaretDown;
  return (
    <div>
      <button
        type="button"
        aria-expanded={open}
        aria-controls={id}
        onClick={() => setOpen((prev) => !prev)}
        className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#0F766E] hover:underline cursor-pointer"
      >
        <Ruler size={16} />
        Prévia 2D
        <Caret size={14} />
      </button>
      <div id={id} hidden={!open}>
        {open && (
          <div className="mt-3 rounded-md border border-[#E2E8F0] bg-[#F8FAFC] p-3">
            <RoomPlan name={room.name} input={input} onAddOpenings={onAddOpenings} />
          </div>
        )}
      </div>
    </div>
  );
}
