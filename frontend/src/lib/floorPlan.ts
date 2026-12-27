import { formatNumber } from "@/lib/format";
import type {
  DoorSide,
  DoorSwing,
  DoorType,
  LayingPattern,
  Opening,
  OpeningKind,
  OpeningWall,
  SurfaceType,
} from "@/types/domain";

/** Geometria da prévia 2D: funções puras, sem rede nem DOM. Nada daqui entra nos cálculos de material. */

export const WALL_LABELS: Record<OpeningWall, string> = {
  SUPERIOR: "superior",
  INFERIOR: "inferior",
  ESQUERDA: "esquerda",
  DIREITA: "direita",
  FRONTAL: "frontal",
};

export const DOOR_TYPE_LABELS: Record<DoorType, string> = {
  ABRIR: "de abrir, 1 folha",
  ABRIR_DUPLA: "de abrir, 2 folhas",
  CORRER: "de correr",
};

const EPSILON = 1e-6;
const ROOM_WALLS: OpeningWall[] = ["SUPERIOR", "INFERIOR", "ESQUERDA", "DIREITA"];
/** Sem parede informada, portas e janelas começam por paredes opostas. */
const AUTO_WALLS: Record<OpeningKind, OpeningWall[]> = {
  porta: ["INFERIOR", "ESQUERDA", "DIREITA", "SUPERIOR"],
  janela: ["SUPERIOR", "DIREITA", "ESQUERDA", "INFERIOR"],
};

/** Medidas do desenho, nas unidades do viewBox. */
const VIEW_WIDTH = 360;
const MARGIN = { top: 38, bottom: 18, left: 44 };
const MAX_DRAWING = { width: 290, height: 230 };
const MIN_SIDE = 24;
export const WALL_THICKNESS = 6;
/** Acima desta largura, a porta tem duas folhas: por padrão na de abrir, e sempre na de correr. */
const DOUBLE_LEAF_FROM_M = 1.2;
/** Espaço que a folha de correr e a seta ocupam ao lado da parede. */
const SLIDING_DEPTH = 13;
const USUAL_SILL_M = 1;
const MAX_DRAWN = 40;

export interface PlanInput {
  surfaceType: SurfaceType;
  widthM: number;
  lengthM: number;
  heightM: number;
  openings: Opening[];
  openingsSource: "LISTA" | "MANUAL";
  manualAreaM2: number;
  /** Paginação do piso, ou null sem piso a revestir. */
  tilePattern: LayingPattern | null;
}

export interface Box {
  x: number;
  y: number;
  w: number;
  h: number;
}

export interface DoorLine {
  d: string;
  /** Dentro do cômodo: não pode atravessar a parede oposta. */
  clipped: boolean;
  /** Onde a folha de correr fica quando aberta. */
  dashed?: boolean;
}

export interface PlacedOpening extends Box {
  key: string;
  kind: OpeningKind;
  description: string;
  /** Folhas, arcos e setas da porta. */
  leaves: DoorLine[];
  illustrative: boolean;
  conflict: boolean;
}

export interface FloorPlan {
  view: "PLANTA" | "FRONTAL";
  viewWidth: number;
  viewHeight: number;
  /** Face interna das paredes, ou a face do muro. */
  face: Box;
  horizontalM: number;
  verticalM: number;
  /** Lados tão diferentes que o menor foi engrossado para aparecer. */
  distorted: boolean;
  /** Espaço ocupado acima e à esquerda por portas que abrem para fora; as cotas ficam depois dele. */
  outside: { top: number; left: number };
  openings: PlacedOpening[];
  issues: string[];
  hasIllustrativePositions: boolean;
  unplacedOpeningsAreaM2: number;
  tilePattern: LayingPattern | null;
  /** Há espaço livre no centro para escrever a área do piso. */
  showAreaLabel: boolean;
  floorAreaM2: number;
  grossWallAreaM2: number;
  openingsAreaM2: number;
  netWallAreaM2: number;
}

interface Piece {
  key: string;
  opening: Opening;
  name: string;
  wall: OpeningWall | null;
  offset: number | null;
}

interface Gap {
  start: number;
  free: number;
  pieces: Piece[];
}

interface Spot {
  piece: Piece;
  wall: OpeningWall;
  start: number;
  conflict: boolean;
}

const positive = (value: number) => (Number.isFinite(value) && value > 0 ? value : 0);
const round2 = (value: number) => Math.round((value + Number.EPSILON) * 100) / 100;

/** Metros com duas casas, como nas cotas de um desenho. */
export function formatMeters(value: number): string {
  return value.toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

export function wallsFor(surfaceType: SurfaceType): OpeningWall[] {
  return surfaceType === "MURO" ? ["FRONTAL"] : ROOM_WALLS;
}

export function wallLength(wall: OpeningWall, widthM: number, lengthM: number): number {
  return wall === "SUPERIOR" || wall === "INFERIOR" ? widthM : lengthM;
}

export function openingName(opening: Opening, index: number): string {
  const name = `${opening.kind === "porta" ? "Porta" : "Janela"} ${index + 1}`;
  return opening.label.trim() ? `${name} (${opening.label.trim()})` : name;
}

/** A posição que vale: a parede precisa existir nesta superfície, e a distância pede parede e quantidade 1. */
export function openingPosition(
  opening: Opening,
  surfaceType: SurfaceType,
): { wall: OpeningWall | null; offset_m: number | null } {
  const wall = opening.wall && wallsFor(surfaceType).includes(opening.wall) ? opening.wall : null;
  const offset = wall && opening.quantity === 1 ? (opening.offset_m ?? null) : null;
  return { wall, offset_m: offset };
}

/** A porta como é desenhada: sem tipo informado, só a largura decide se são uma ou duas folhas. */
export function doorStyle(opening: Opening): { type: DoorType; side: DoorSide; swing: DoorSwing; twoLeaves: boolean } {
  const wide = opening.width_m > DOUBLE_LEAF_FROM_M;
  const type = opening.door_type ?? (wide ? "ABRIR_DUPLA" : "ABRIR");
  return {
    type,
    side: opening.door_side ?? "INICIO",
    swing: opening.door_swing ?? "DENTRO",
    twoLeaves: type === "ABRIR_DUPLA" || (type === "CORRER" && wide),
  };
}

/** O que dá para escolher: duas folhas não têm lado, e a de correr com duas corre dentro do próprio vão. */
export function doorChoices(opening: Opening, surfaceType: SurfaceType): { side: boolean; swing: boolean } {
  const { type, twoLeaves } = doorStyle(opening);
  const plan = opening.kind === "porta" && surfaceType !== "MURO";
  return { side: plan && !twoLeaves, swing: plan && !(type === "CORRER" && twoLeaves) };
}

/** Os campos da porta que valem para este vão, prontos para gravar. */
export function doorFields(
  opening: Opening,
  surfaceType: SurfaceType,
): Required<Pick<Opening, "door_type" | "door_side" | "door_swing">> {
  const choices = doorChoices(opening, surfaceType);
  return {
    door_type: opening.kind === "porta" ? (opening.door_type ?? null) : null,
    door_side: choices.side ? (opening.door_side ?? null) : null,
    door_swing: choices.swing ? (opening.door_swing ?? null) : null,
  };
}

/** Espelho da regra do backend: o motivo de o vão não caber na parede escolhida, ou null. */
export function positionProblem(
  opening: Opening,
  index: number,
  surfaceType: SurfaceType,
  widthM: number,
  lengthM: number,
): string | null {
  const { wall, offset_m: offset } = openingPosition(opening, surfaceType);
  if (!wall) return null;
  const available = wallLength(wall, widthM, lengthM);
  const needed = (offset ?? 0) + opening.width_m * opening.quantity;
  if ((offset ?? 0) >= 0 && needed <= available + EPSILON) return null;
  return `${openingName(opening, index)}: ocupa até ${formatNumber(needed)} m da parede ${WALL_LABELS[wall]}, que tem ${formatNumber(available)} m.`;
}

/** Trechos livres da parede, entre os vãos com distância informada. */
function freeGaps(length: number, taken: [number, number][]): Gap[] {
  const gaps: Gap[] = [];
  let cursor = 0;
  for (const [start, end] of [...taken].sort((a, b) => a[0] - b[0])) {
    if (start > cursor + EPSILON) gaps.push({ start: cursor, free: start - cursor, pieces: [] });
    cursor = Math.max(cursor, end);
  }
  if (length > cursor + EPSILON) gaps.push({ start: cursor, free: length - cursor, pieces: [] });
  return gaps;
}

/** Vãos com distância ficam onde foram postos; os outros se repartem pelo espaço que sobra. */
function placePieces(pieces: Piece[], walls: OpeningWall[], lengthOf: (wall: OpeningWall) => number) {
  const spots: Spot[] = [];
  const issues: string[] = [];
  const gaps = new Map<OpeningWall, Gap[]>();

  for (const wall of walls) {
    const fixed = pieces
      .filter((p) => p.wall === wall && p.offset !== null)
      .map((piece) => ({ piece, wall, start: piece.offset ?? 0, conflict: false }))
      .sort((a, b) => a.start - b.start);
    let previous: Spot | null = null;
    for (const spot of fixed) {
      const end = spot.start + spot.piece.opening.width_m;
      if (spot.start < 0 || end > lengthOf(wall) + EPSILON) {
        spot.conflict = true;
        issues.push(`${spot.piece.name} passa da parede ${WALL_LABELS[wall]}.`);
      }
      const previousEnd: number = previous ? previous.start + previous.piece.opening.width_m : 0;
      if (previous && spot.start < previousEnd - EPSILON) {
        previous.conflict = spot.conflict = true;
        issues.push(`${previous.piece.name} e ${spot.piece.name} se sobrepõem.`);
      }
      if (!previous || end > previousEnd) previous = spot;
    }
    spots.push(...fixed);
    gaps.set(
      wall,
      freeGaps(
        lengthOf(wall),
        fixed.map((s) => [s.start, s.start + s.piece.opening.width_m]),
      ),
    );
  }

  const count = (wall: OpeningWall) =>
    spots.filter((s) => s.wall === wall).length +
    (gaps.get(wall) ?? []).reduce((sum, gap) => sum + gap.pieces.length, 0);
  const roomiest = (wall: OpeningWall, width: number) =>
    (gaps.get(wall) ?? [])
      .filter((gap) => gap.free >= width - EPSILON)
      .sort((a, b) => b.free - a.free)[0];

  // Primeiro os que têm parede; em cada grupo, os mais largos, que têm menos opções
  const floating = pieces
    .filter((p) => p.offset === null)
    .sort((a, b) => Number(!a.wall) - Number(!b.wall) || b.opening.width_m - a.opening.width_m);
  for (const piece of floating) {
    const width = piece.opening.width_m;
    const options = piece.wall ? [piece.wall] : walls.length === 1 ? walls : AUTO_WALLS[piece.opening.kind];
    const wall = options
      .filter((option) => roomiest(option, width))
      .sort((a, b) => count(a) - count(b))[0];
    const gap = wall && roomiest(wall, width);
    if (gap) {
      gap.free -= width;
      gap.pieces.push(piece);
    } else {
      const where = piece.wall ? `no espaço livre da parede ${WALL_LABELS[piece.wall]}` : "no espaço livre das paredes";
      issues.push(`${piece.name} não cabe ${where}.`);
    }
  }
  for (const [wall, wallGaps] of gaps) {
    for (const gap of wallGaps) {
      const space = Math.max(0, gap.free) / (gap.pieces.length + 1);
      let cursor = gap.start;
      for (const piece of gap.pieces) {
        cursor += space;
        spots.push({ piece, wall, start: cursor, conflict: false });
        cursor += piece.opening.width_m;
      }
    }
  }
  return { spots, issues };
}

const n = (value: number) => value.toFixed(2);

/** Quanto a porta avança a partir da parede, com `size` sendo a largura do vão no desenho. */
function doorDepth(opening: Opening, size: number): number {
  const { type, twoLeaves } = doorStyle(opening);
  if (type === "CORRER") return SLIDING_DEPTH;
  return twoLeaves ? size / 2 : size;
}

/** Folhas, arcos e setas na planta. `box` é o vão, na espessura da parede. */
function doorLeaves(opening: Opening, wall: OpeningWall, box: Box): DoorLine[] {
  const { type, side, swing, twoLeaves } = doorStyle(opening);
  const horizontal = wall === "SUPERIOR" || wall === "INFERIOR";
  const inside = swing === "DENTRO";
  const inward = wall === "SUPERIOR" || wall === "ESQUERDA" ? 1 : -1;
  const out = inside ? inward : -inward;
  const start = horizontal ? box.x : box.y;
  const size = horizontal ? box.w : box.h;
  const near = horizontal ? box.y : box.x;
  const edge = out > 0 ? near + WALL_THICKNESS : near;
  const at = (along: number, across: number) => (horizontal ? `${n(along)} ${n(across)}` : `${n(across)} ${n(along)}`);
  const line = (from: number, to: number, across: number) => `M${at(from, across)} L${at(to, across)}`;
  const arrow = (from: number, to: number, across: number) => {
    const back = to - Math.sign(to - from) * 4;
    return `${line(from, to, across)} M${at(back, across - 3)} L${at(to, across)} L${at(back, across + 3)}`;
  };

  if (type === "CORRER" && twoLeaves) {
    // Duas folhas em trilhos paralelos, dentro do vão
    const middle = start + size / 2;
    const overlap = size * 0.04;
    const across = edge + out * 7;
    return [
      { d: line(start, middle + overlap, near + 2), clipped: false },
      { d: line(middle - overlap, start + size, near + WALL_THICKNESS - 2), clipped: false },
      { d: arrow(start + size * 0.15, start + size * 0.4, across), clipped: true },
      { d: arrow(start + size * 0.85, start + size * 0.6, across), clipped: true },
    ];
  }
  if (type === "CORRER") {
    // A folha fecha o vão e corre ao lado da parede, para o lado escolhido
    const toStart = side === "INICIO";
    const across = edge + out * 3;
    const [from, to] = toStart ? [start + size * 0.8, start + size * 0.2] : [start + size * 0.2, start + size * 0.8];
    return [
      { d: line(start, start + size, across), clipped: inside },
      { d: toStart ? line(start, start - size, across) : line(start + size, start + 2 * size, across), clipped: inside, dashed: true },
      { d: arrow(from, to, edge + out * 9), clipped: inside },
    ];
  }

  const depth = doorDepth(opening, size);
  const leaf = (from: number, direction: 1 | -1): DoorLine => {
    const sweep = (horizontal ? 1 : -1) * out * direction > 0 ? 0 : 1;
    const tip = edge + out * depth;
    return {
      d: `${line(from, from, edge)} L${at(from, tip)} A${n(depth)} ${n(depth)} 0 0 ${sweep} ${at(from + direction * depth, edge)}`,
      clipped: inside,
    };
  };
  if (twoLeaves) return [leaf(start, 1), leaf(start + size, -1)];
  return [side === "INICIO" ? leaf(start, 1) : leaf(start + size, -1)];
}

/** No muro, visto de frente: a divisão das folhas e as setas da porta de correr. */
function frontDoorLines(opening: Opening, box: Box): DoorLine[] {
  const { type, twoLeaves } = doorStyle(opening);
  const y = box.y + box.h / 2;
  const middle = box.x + box.w / 2;
  const arrow = (from: number, to: number) => {
    const back = to - Math.sign(to - from) * 4;
    return { d: `M${n(from)} ${n(y)} L${n(to)} ${n(y)} M${n(back)} ${n(y - 3)} L${n(to)} ${n(y)} L${n(back)} ${n(y + 3)}`, clipped: true };
  };
  const lines: DoorLine[] = twoLeaves ? [{ d: `M${n(middle)} ${n(box.y)} L${n(middle)} ${n(box.y + box.h)}`, clipped: true }] : [];
  if (type === "CORRER" && twoLeaves) {
    lines.push(arrow(box.x + box.w * 0.15, box.x + box.w * 0.4), arrow(box.x + box.w * 0.85, box.x + box.w * 0.6));
  } else if (type === "CORRER") {
    lines.push(arrow(box.x + box.w * 0.8, box.x + box.w * 0.2));
  }
  return lines;
}

function describe(piece: Piece, wall: OpeningWall): string {
  const { width_m, height_m, kind, door_type } = piece.opening;
  const type = kind === "porta" && door_type ? ` ${DOOR_TYPE_LABELS[door_type]},` : "";
  const where =
    piece.offset === null
      ? "posição ilustrativa"
      : `parede ${WALL_LABELS[wall]}, a ${formatMeters(piece.offset)} m do canto`;
  return `${piece.name}: ${formatMeters(width_m)} × ${formatMeters(height_m)} m,${type} ${where}`;
}

/** O desenho completo, ou null enquanto as medidas não formam uma superfície. */
export function buildFloorPlan(input: PlanInput): FloorPlan | null {
  const isWall = input.surfaceType === "MURO";
  const heightM = positive(input.heightM);
  const lengthM = positive(input.lengthM);
  const widthM = isWall ? 0 : positive(input.widthM);
  const horizontalM = isWall ? lengthM : widthM;
  const verticalM = isWall ? heightM : lengthM;
  if (!horizontalM || !verticalM) return null;

  const scale = Math.min(MAX_DRAWING.width / horizontalM, MAX_DRAWING.height / verticalM);
  const w = Math.max(MIN_SIDE, horizontalM * scale);
  const h = Math.max(MIN_SIDE, verticalM * scale);
  const scaleX = w / horizontalM;
  const scaleY = h / verticalM;

  const valid = input.openings
    .map((opening, index) => ({ opening, index }))
    .filter(({ opening }) => positive(opening.width_m) && positive(opening.height_m) && positive(opening.quantity));
  const pieces: Piece[] = [];
  let hidden = 0;
  for (const { opening, index } of valid) {
    const { wall, offset_m } = openingPosition(opening, input.surfaceType);
    const offset = offset_m !== null && Number.isFinite(offset_m) ? offset_m : null;
    const quantity = Math.floor(opening.quantity);
    const drawn = Math.min(quantity, MAX_DRAWN - pieces.length);
    hidden += quantity - drawn;
    for (let i = 0; i < drawn; i++) {
      pieces.push({ key: `${index}-${i}`, opening, name: openingName(opening, index), wall, offset });
    }
  }

  const lengthOf = (wall: OpeningWall) => wallLength(wall, widthM, lengthM);
  const { spots, issues } = placePieces(pieces, wallsFor(input.surfaceType), lengthOf);
  if (hidden > 0) issues.push(`Mais ${hidden} ${hidden === 1 ? "vão não desenhado" : "vãos não desenhados"}.`);
  const tooTall = new Set(
    heightM ? valid.filter(({ opening }) => opening.height_m > heightM + EPSILON).map(({ opening }) => opening) : [],
  );
  for (const { opening, index } of valid) {
    if (tooTall.has(opening)) {
      issues.push(`${openingName(opening, index)} é mais alta que a parede.`);
    }
  }

  // Quanto as portas avançam em cada parede, para dentro e para fora
  const depths = { SUPERIOR: 0, INFERIOR: 0, ESQUERDA: 0, DIREITA: 0, FRONTAL: 0 };
  const outer = { ...depths };
  for (const { piece, wall } of spots) {
    if (piece.opening.kind !== "porta" || wall === "FRONTAL") continue;
    const scaleOf = wall === "SUPERIOR" || wall === "INFERIOR" ? scaleX : scaleY;
    const side = doorFields(piece.opening, input.surfaceType).door_swing === "FORA" ? outer : depths;
    side[wall] = Math.max(side[wall], doorDepth(piece.opening, Math.min(piece.opening.width_m, lengthOf(wall)) * scaleOf));
  }
  const drawable = VIEW_WIDTH - MARGIN.left;
  const sideMargin = (drawable - w) / 2 - WALL_THICKNESS;
  const face: Box = { x: MARGIN.left + sideMargin + outer.ESQUERDA, y: MARGIN.top + outer.SUPERIOR, w, h };
  const openings = spots.map((spot): PlacedOpening => {
    const { piece, wall } = spot;
    const horizontal = wall === "SUPERIOR" || wall === "INFERIOR" || wall === "FRONTAL";
    const total = lengthOf(wall);
    // Com medida errada, o desenho para na ponta da parede e o vão aparece como conflito
    const start = Math.min(Math.max(0, spot.start), total);
    const size = Math.max(0, Math.min(total, spot.start + piece.opening.width_m) - start);
    let box: Box;
    if (wall === "FRONTAL") {
      const height = Math.min(piece.opening.height_m, verticalM);
      const sill = piece.opening.kind === "porta" ? 0 : Math.min(USUAL_SILL_M, (verticalM - height) / 2);
      box = {
        x: face.x + start * scaleX,
        y: face.y + (verticalM - height - sill) * scaleY,
        w: size * scaleX,
        h: height * scaleY,
      };
    } else if (horizontal) {
      const y = wall === "SUPERIOR" ? face.y - WALL_THICKNESS : face.y + h;
      box = { x: face.x + start * scaleX, y, w: size * scaleX, h: WALL_THICKNESS };
    } else {
      const x = wall === "ESQUERDA" ? face.x - WALL_THICKNESS : face.x + w;
      box = { x, y: face.y + start * scaleY, w: WALL_THICKNESS, h: size * scaleY };
    }
    let leaves: DoorLine[] = [];
    if (piece.opening.kind === "porta" && size > 0) {
      const door = { ...piece.opening, ...doorFields(piece.opening, input.surfaceType) };
      leaves = wall === "FRONTAL" ? frontDoorLines(door, box) : doorLeaves(door, wall, box);
    }
    return {
      ...box,
      key: piece.key,
      kind: piece.opening.kind,
      description: describe(piece, wall),
      leaves,
      illustrative: piece.offset === null,
      conflict: spot.conflict || tooTall.has(piece.opening),
    };
  });

  const useList = input.openings.length > 0 && input.openingsSource === "LISTA";
  const listArea = valid.reduce((sum, { opening: o }) => sum + o.width_m * o.height_m * o.quantity, 0);
  const openingsAreaM2 = useList ? listArea : positive(input.manualAreaM2);
  const grossWall = isWall ? lengthM * heightM : 2 * (widthM + lengthM) * heightM;
  return {
    view: isWall ? "FRONTAL" : "PLANTA",
    viewWidth: VIEW_WIDTH + outer.ESQUERDA + outer.DIREITA,
    viewHeight: MARGIN.top + h + MARGIN.bottom + outer.SUPERIOR + outer.INFERIOR,
    face,
    horizontalM,
    verticalM,
    distorted: Math.abs(scaleX / scaleY - 1) > 0.01,
    outside: { top: outer.SUPERIOR, left: outer.ESQUERDA },
    openings,
    issues,
    hasIllustrativePositions: pieces.some((piece) => piece.offset === null),
    unplacedOpeningsAreaM2: input.openings.length === 0 ? round2(openingsAreaM2) : 0,
    tilePattern: isWall ? null : input.tilePattern,
    showAreaLabel:
      !isWall && w - 2 * Math.max(depths.ESQUERDA, depths.DIREITA) >= 84 && h - 2 * Math.max(depths.SUPERIOR, depths.INFERIOR) >= 30,
    floorAreaM2: round2(widthM * lengthM),
    grossWallAreaM2: round2(grossWall),
    openingsAreaM2: round2(openingsAreaM2),
    netWallAreaM2: round2(Math.max(0, grossWall - openingsAreaM2)),
  };
}
