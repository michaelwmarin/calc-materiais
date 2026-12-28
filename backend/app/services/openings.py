"""Doors and windows of a project as text, for the PDF report: one line per opening, and a summary to quote them."""

from dataclasses import dataclass

from app.models.room import Room
from app.schemas.calculation import DoorType, ExtrasConfig, Opening
from app.schemas.room import WALL_LABELS
from app.services.finishes import openings_list_area
from app.services.formatting import _fmt_measure_pt, _fmt_num_pt
from app.services.rooms import room_openings_area

# The words and defaults of the form: keep them as in DOOR_TYPE_LABELS and doorStyle(), in floorPlan.ts
DOOR_TYPE_LABELS: dict[DoorType, str] = {
    "ABRIR": "de abrir, 1 folha",
    "ABRIR_DUPLA": "de abrir, 2 folhas",
    "CORRER": "de correr",
}
DOUBLE_LEAF_FROM_M = 1.2


@dataclass(frozen=True)
class OpeningLine:
    room: str
    kind: str
    quantity: str
    size: str
    area: str
    position: str


@dataclass(frozen=True)
class SummaryLine:
    kind: str
    size: str
    quantity: int
    area_m2: float


@dataclass(frozen=True)
class OpeningsReport:
    lines: list[OpeningLine]
    summary: list[SummaryLine]
    pieces: int
    listed_area_m2: float
    # Always the sum of the openings column in the table of rooms, as printed
    total_area_m2: float


def _door_type(opening: Opening) -> DoorType:
    return opening.door_type or ("ABRIR_DUPLA" if opening.width_m > DOUBLE_LEAF_FROM_M else "ABRIR")


def _kind(opening: Opening) -> str:
    return "Janela" if opening.kind == "janela" else f"Porta {DOOR_TYPE_LABELS[_door_type(opening)]}"


def _direction(opening: Opening, is_wall: bool) -> str:
    """How the door opens, when that applies: two leaves have no side, and a wall is not seen from above."""
    if opening.kind != "porta" or is_wall:
        return ""
    if not (opening.door_type or opening.door_side or opening.door_swing):
        return "abertura não informada"
    door_type = _door_type(opening)
    inside = opening.door_swing != "FORA"
    if door_type == "ABRIR_DUPLA":
        return f"abre para {'dentro' if inside else 'fora'}"
    if door_type == "CORRER" and opening.width_m > DOUBLE_LEAF_FROM_M:
        return ""
    if opening.wall is None:
        sides = "esquerda ou cima", "direita ou baixo"
    elif opening.wall in ("ESQUERDA", "DIREITA"):
        sides = "cima", "baixo"
    else:
        sides = "esquerda", "direita"
    side = sides[opening.door_side == "FIM"]
    if door_type == "CORRER":
        return f"corre para: {side}; por {'dentro' if inside else 'fora'}"
    return f"dobradiças: {side}; abre para {'dentro' if inside else 'fora'}"


def _position(opening: Opening) -> str:
    if opening.wall is None:
        return "Não definida"
    wall = f"Parede {WALL_LABELS[opening.wall]}"
    if opening.offset_m is None:
        return f"{wall}, posição ilustrativa"
    corner = "de cima" if opening.wall in ("ESQUERDA", "DIREITA") else "da esquerda"
    return f"{wall}, a {_fmt_measure_pt(opening.offset_m)}\xa0m do canto {corner}"


def _size(opening: Opening) -> str:
    return f"{_fmt_measure_pt(opening.width_m)} × {_fmt_measure_pt(opening.height_m)} m"


def _summarize(openings: list[Opening]) -> list[SummaryLine]:
    """Same kind, type and size. The side and the direction stay out: they are read on the plan, not on the door."""
    types = list(DOOR_TYPE_LABELS)
    groups: dict[tuple[int, float, float], list[Opening]] = {}
    for opening in openings:
        order = types.index(_door_type(opening)) if opening.kind == "porta" else len(types)
        groups.setdefault((order, round(opening.width_m, 4), round(opening.height_m, 4)), []).append(opening)
    summary = []
    for _, group in sorted(groups.items(), key=lambda entry: entry[0]):
        labels = ", ".join(dict.fromkeys(o.label for o in group if o.label))
        summary.append(SummaryLine(
            kind=_kind(group[0]) + (f" ({labels})" if labels else ""),
            size=_size(group[0]),
            quantity=sum(o.quantity for o in group),
            area_m2=openings_list_area(group),
        ))
    return summary


def build_openings_report(rooms: list[Room]) -> OpeningsReport:
    lines: list[OpeningLine] = []
    listed: list[Opening] = []
    total = listed_area = 0.0
    for room in rooms:
        extras = ExtrasConfig.model_validate(room.extras_config or {})
        used = round(room_openings_area(room), 2)
        area = round(openings_list_area(extras.openings), 2)
        total += used
        listed_area += area
        listed += extras.openings
        for opening in extras.openings:
            kind = _kind(opening) + (f" ({opening.label})" if opening.label else "")
            direction = _direction(opening, is_wall=room.surface_type == "MURO")
            lines.append(OpeningLine(
                room=room.name,
                kind=f"{kind} — {direction}" if direction else kind,
                quantity=str(opening.quantity),
                size=_size(opening),
                area=_fmt_num_pt(openings_list_area([opening]), 2),
                position=_position(opening),
            ))
        # The room discounts the figure typed by hand, not the list: without this line the total would not add up
        if (difference := round(used - area, 2)) != 0:
            kind = "Ajuste para a área digitada no cômodo" if extras.openings else "Área digitada no cômodo, sem lista"
            lines.append(OpeningLine(room.name, kind, "–", "–", _fmt_num_pt(difference, 2), "–"))
    return OpeningsReport(
        lines=lines,
        summary=_summarize(listed),
        pieces=sum(o.quantity for o in listed),
        listed_area_m2=round(listed_area, 2),
        total_area_m2=round(total, 2),
    )
