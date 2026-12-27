"""Compares two lists of materials: two scenarios of a room, or two revisions of a project.

The rooms of a scenario are built in memory and never join a session, so nothing can be saved from here.
"""

from collections import defaultdict

from app.models.project import Project
from app.models.room import Room
from app.schemas.calculation import ShoppingListItem, ShoppingListResponse
from app.schemas.comparison import (
    ComparisonResponse,
    ComparisonRow,
    ComparisonStage,
    MaterialItem,
    MaterialList,
    PurchaseUnit,
    ScenarioSummary,
)
from app.schemas.room import RoomCreate
from app.services.aggregator import build_shopping_list
from app.services.calculator import PAINT_CAN_LITERS, PAINT_GALLON_LITERS, split_paint_containers
from app.services.formatting import _fmt_qty_pt
from app.services.rooms import room_from_payload
from app.services.stages import STAGE_LABELS
from app.services.units import unit_text


def calculate_room_list(payload: RoomCreate, loss_override_pct: float | None = None) -> ShoppingListResponse:
    """The shopping list of a single room that is not saved anywhere."""
    project = Project(id="", name=payload.name)
    return build_shopping_list(project, [Room(**room_from_payload(payload))], loss_override_pct)


def compare_rooms(a: RoomCreate, b: RoomCreate, loss_override_pct: float | None = None) -> ComparisonResponse:
    lists = [of_the_place(material_list(calculate_room_list(room, loss_override_pct)), "cenário") for room in (a, b)]
    return compare_lists(*lists, other_products=_products_that_differ(a, b))


def material_list(shopping_list: ShoppingListResponse, with_memory: bool = True) -> MaterialList:
    """What a comparison needs from a shopping list, with or without the calculation memory."""
    return MaterialList(
        floor_area_m2=shopping_list.total_floor_area_m2,
        wall_area_m2=shopping_list.total_wall_area_m2,
        cement_note=shopping_list.cement_note,
        loss_override_pct=shopping_list.loss_override_pct,
        items=[_describe(item, with_memory) for item in shopping_list.items],
    )


def compare_lists(
    a: MaterialList, b: MaterialList, other_products: frozenset[str] = frozenset()
) -> ComparisonResponse:
    """Any two lists, side by side. `other_products`: groups with one key and a different product on each side."""
    rows = [_row(*pair, other_products) for pair in _align(a.items, b.items)]
    order = {stage: position for position, stage in enumerate(STAGE_LABELS)}
    rows.sort(key=lambda row: order[row.stage])  # stable: inside a stage, the order of the list
    by_stage = defaultdict(list)
    for row in rows:
        by_stage[row.stage].append(row)
    return ComparisonResponse(
        a=_summary(a),
        b=_summary(b),
        loss_override_pct=a.loss_override_pct,
        rows=rows,
        stages=[
            ComparisonStage(
                stage=stage,
                label=STAGE_LABELS[stage],
                items_a=sum(row.a is not None for row in group),
                items_b=sum(row.b is not None for row in group),
                changed=sum(not _is_equal(row) for row in group),
            )
            for stage, group in by_stage.items()
        ],
    )


def _products_that_differ(a: RoomCreate, b: RoomCreate) -> frozenset[str]:
    """The yield or the consumption tells one product from another, but it is not part of the item key."""
    figures = []
    for room in (a, b):
        painting = room.painting_config
        proofing = room.extras_config.waterproofing if room.extras_config else None
        figures.append(
            {
                "pintura:paint": painting and painting.paint_yield_m2_per_l,
                "pintura:sealer": painting and painting.sealer_yield_m2_per_l,
                "pintura:putty": painting and painting.putty_consumption_kg_m2,
                "impermeabilizacao:polymer-mortar": proofing and proofing.polymer.consumption_kg_m2,
                "impermeabilizacao:acrylic-membrane": proofing and proofing.acrylic.consumption_kg_m2,
            }
        )
    first, second = figures
    return frozenset(group for group in first if first[group] != second[group])


def _group(item: MaterialItem) -> str:
    """The material without its variant: any block, or any box of floor tiles."""
    parts = item.item_key.split(":")
    return ":".join(parts[:3] if parts[1] == "tiles" else parts[:2])


def _same_tile(a: MaterialItem, b: MaterialItem) -> bool:
    """The laying pattern is part of the key, but the tile and its box are the same."""
    first, second = (item.item_key.split(":") for item in (a, b))
    return first[1] == "tiles" and first[-1] == second[-1]


def _align(
    a: list[MaterialItem], b: list[MaterialItem]
) -> list[tuple[MaterialItem | None, MaterialItem | None]]:
    """Pairs the same item and then, in what is left, the only variant of a material on each side."""
    keys_a, keys_b = {item.item_key for item in a}, {item.item_key: item for item in b}
    left_a, left_b = defaultdict(list), defaultdict(list)
    for items, others, left in ((a, keys_b, left_a), (b, keys_a, left_b)):
        for item in items:
            if item.item_key not in others:
                left[_group(item)].append(item)
    variants = {
        items[0].item_key: left_b[group][0]
        for group, items in left_a.items()
        if len(items) == 1 and len(left_b.get(group, [])) == 1
    }
    matches = {**keys_b, **variants}
    pairs = [(item, matches.get(item.item_key)) for item in a]
    paired = {match.item_key for _, match in pairs if match}
    return [*pairs, *((None, item) for item in b if item.item_key not in paired)]


def _row(a: MaterialItem | None, b: MaterialItem | None, other_products: frozenset[str]) -> ComparisonRow:
    item = a or b
    assert item
    row = ComparisonRow(key=item.item_key, stage=item.stage, same_product=False, a=a, b=b)
    if a and b:
        if a.item_key == b.item_key:
            row.same_product = _group(a) not in other_products
        else:
            row.key = _group(a)
            row.same_product = _same_tile(a, b)
        if a.unit == b.unit:
            row.difference = round(b.quantity - a.quantity, 2)
            row.difference_pct = round((b.quantity - a.quantity) / a.quantity * 100, 1) if a.quantity else None
    return row


def _is_equal(row: ComparisonRow) -> bool:
    return row.same_product and row.difference == 0


def _describe(item: ShoppingListItem, with_memory: bool) -> MaterialItem:
    calculation = item.calculation
    assert calculation and item.stage and item.item_key
    return MaterialItem(
        item_key=item.item_key,
        stage=item.stage,
        material=item.material,
        specification=item.specification,
        quantity=item.quantity,
        unit=item.unit,
        quantity_text=f"{_fmt_qty_pt(item.quantity)} {unit_text(item.unit, item.quantity)}",
        packaging_note=item.packaging_note,
        packages=_packages(item, calculation.unrounded_quantity),
        formula=" + ".join(parcel.formula for parcel in calculation.parcels) if with_memory else None,
        rounding=calculation.rounding if with_memory else None,
    )


def _packages(item: ShoppingListItem, demand: float) -> list[PurchaseUnit]:
    if item.package_quantity is None:
        return [PurchaseUnit(unit=unit_text(item.unit, 1), quantity=item.quantity)]
    cans, gallons = split_paint_containers(demand)
    sizes = (("lata", PAINT_CAN_LITERS, cans), ("galão", PAINT_GALLON_LITERS, gallons))
    return [
        PurchaseUnit(unit=f"{name} de {_fmt_qty_pt(liters)} L", quantity=count) for name, liters, count in sizes if count
    ]


def _summary(materials: MaterialList) -> ScenarioSummary:
    return ScenarioSummary(
        floor_area_m2=materials.floor_area_m2,
        wall_area_m2=materials.wall_area_m2,
        item_count=len(materials.items),
        cement_note=materials.cement_note,
    )


def of_the_place(materials: MaterialList, place: str) -> MaterialList:
    """The texts of the list speak of the whole project; here there is a single room, called `place` (masculine)."""
    materials.cement_note = _text_of(materials.cement_note, place)
    for item in materials.items:
        item.rounding = _text_of(item.rounding, place)
    return materials


def _text_of(text: str | None, place: str) -> str | None:
    return text and (
        text.replace("Cimento da obra inteira", f"Cimento do {place}")
        .replace("no total da obra", f"no total do {place}")
        .replace("Total da obra", f"Total do {place}")
    )
