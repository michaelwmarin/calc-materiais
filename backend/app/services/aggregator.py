"""Aggregates room calculations into a consolidated shopping list by category."""

from collections import defaultdict
from collections.abc import Hashable
import re
from typing import Iterable
import unicodedata

from app.models.project import Project
from app.models.room import Room
from app.schemas.calculation import (
    ConstructionStage,
    ShoppingListCategoryGroup,
    ShoppingListItem,
    ShoppingListResponse,
    ShoppingListStage,
)
from app.services.calculator import (
    ADHESIVE_BAG_KG,
    CEMENT_BAG_KG,
    LIME_BAG_KG,
    PUTTY_PAIL_KG,
    _ceil_2dp,
    _ceil_clean,
    calculate_room,
    format_grout_packs,
    format_paint_containers,
    split_paint_containers,
)
from app.services.formatting import _fmt_int_pt, _fmt_num_pt, _fmt_trimmed_pt
from app.services.memory import (
    ParcelsByMaterial,
    add_room_parcels,
    build_item_calculation,
    describe_packages,
    new_parcels,
    total_demand,
)
from app.services.whatsapp import build_whatsapp_text

CATEGORY_ORDER = [
    "Alvenaria",
    "Revestimento de Base",
    "Pisos e Azulejos",
    "Pintura",
]
STAGE_BY_CATEGORY: dict[str, ConstructionStage] = {
    "Alvenaria": "ALVENARIA",
    "Revestimento de Base": "REVESTIMENTO_BASE",
    "Pisos e Azulejos": "PISOS_AZULEJOS",
    "Pintura": "PINTURA",
}
STAGE_LABELS: dict[ConstructionStage, str] = {stage: cat for cat, stage in STAGE_BY_CATEGORY.items()}
CEMENT_KEYS: dict[ConstructionStage, str] = {
    "ALVENARIA": "masonry_cement",
    "REVESTIMENTO_BASE": "plaster_cement",
}

TILE_MATERIALS = {
    "FLOOR": "Revestimento de piso (cerâmica / porcelanato)",
    "WALL": "Revestimento de parede (cerâmica / porcelanato)",
}


def _item_key(category: str, key: Hashable) -> str:
    """Stable identity of a material, built from the calculation keys and never from the texts on screen.

    Variants bought apart (block, floor or wall, laying pattern, box size) have different keys.
    Purchases are linked to it: changing the format orphans what was already recorded.
    """
    parts = [STAGE_BY_CATEGORY[category], *(key if isinstance(key, tuple) else (key,))]
    return ":".join(map(_key_part, parts))


def _key_part(part: object) -> str:
    if isinstance(part, float):
        return repr(part)
    text = unicodedata.normalize("NFKD", str(part)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")


def _count_boxes(count: int) -> str:
    return f"{_fmt_int_pt(count)} {'caixa' if count == 1 else 'caixas'}"


def _count_cement_bags(bags: int) -> str:
    return f"{_fmt_int_pt(bags)} {'saco' if bags == 1 else 'sacos'} de {CEMENT_BAG_KG:.0f} kg"


def _build_cement_hint(parcels: ParcelsByMaterial, stage: ConstructionStage) -> str | None:
    """Reminder, in a stage that uses cement, of what the other one still needs."""
    if stage not in CEMENT_KEYS or not parcels.get(CEMENT_KEYS[stage]):
        return None
    others = [
        f"{STAGE_LABELS[other]} ({_count_cement_bags(_ceil_clean(total_demand(rows) / CEMENT_BAG_KG))})"
        for other, key in CEMENT_KEYS.items()
        if other != stage and (rows := parcels.get(key))
    ]
    if not others:
        return None
    return (
        f"Esta etapa não inclui o cimento de {' e '.join(others)}."
        " Em “Todas” está o total para comprar de uma só vez."
    )


def _build_cement_note(parcels: ParcelsByMaterial) -> str | None:
    """Total for buying the cement of every stage at once: each stage rounds its own bags up."""
    demands = [total_demand(parcels[key]) for key in CEMENT_KEYS.values() if parcels.get(key)]
    if len(demands) < 2:
        return None
    by_stage = sum(_ceil_clean(kg / CEMENT_BAG_KG) for kg in demands)
    together = _ceil_clean(sum(demands) / CEMENT_BAG_KG)
    note = f"Cimento da obra inteira (alvenaria + revestimento de base): {_count_cement_bags(together)}"
    if together < by_stage:
        return (
            f"{note} se a compra for feita de uma só vez, {by_stage - together} a menos"
            f" que a soma das etapas ({_fmt_int_pt(by_stage)})."
        )
    return f"{note}, comprando por etapa ou de uma só vez."


def _variants(parcels: ParcelsByMaterial, prefix: str) -> list[tuple]:
    """Sorted keys of a material sold in variants, such as ("blocks", <label>, <type>)."""
    return sorted(k for k in parcels if isinstance(k, tuple) and k[0] == prefix)


def _only_stage(shopping_list: ShoppingListResponse, stage: ConstructionStage) -> ShoppingListResponse:
    """The same list with a single stage; the whole-project cement note does not apply to it."""
    view = shopping_list.model_copy(
        update={
            "stage": stage,
            "categories": [g for g in shopping_list.categories if STAGE_BY_CATEGORY[g.category] == stage],
            "items": [i for i in shopping_list.items if i.stage == stage],
            "cement_note": None,
        }
    )
    view.whatsapp_text = build_whatsapp_text(view)
    return view


def build_shopping_list(
    project: Project,
    rooms: Iterable[Room],
    loss_override_pct: float | None = None,
    stage: ConstructionStage | None = None,
) -> ShoppingListResponse:
    """Sum material demands across all rooms of a project and compute optimal packaging.

    `stage` keeps only the materials of one construction stage; quantities do not change.
    """
    room_list = list(rooms)
    total_floor = 0.0
    total_wall = 0.0

    parcels = new_parcels()

    for room in room_list:
        calc = calculate_room(
            width_m=room.width_m,
            length_m=room.length_m,
            ceiling_height_m=room.ceiling_height_m,
            openings_area_m2=room.openings_area_m2,
            surface_type=room.surface_type,  # type: ignore[arg-type]
            masonry_config=room.masonry_config,
            plaster_config=room.plaster_config,
            tiling_config=room.tiling_config,
            painting_config=room.painting_config,
            loss_override_pct=loss_override_pct,
        )
        total_floor += calc.geometry.floor_area_m2
        total_wall += calc.geometry.net_wall_area_m2

        add_room_parcels(parcels, room, calc)

    items: list[ShoppingListItem] = []

    def add_bags(category: str, key: Hashable, material: str, bag_kg: float, package: str = "sacos") -> None:
        """Material bought in closed bags or pails, from a demand in kg."""
        if rows := parcels.get(key):
            kg = total_demand(rows)
            bags = _ceil_clean(kg / bag_kg)
            label = "Barrica/saco" if package == "barricas" else "Saco"
            items.append(
                ShoppingListItem(
                    item_key=_item_key(category, key),
                    category=category,
                    material=material,
                    specification=f"{label} {bag_kg:.0f} kg (consumo estimado: {_fmt_num_pt(kg, 1)} kg)",
                    quantity=float(bags),
                    unit=f"{package} {bag_kg:.0f} kg",
                    calculation=build_item_calculation(
                        rows, describe_packages(kg, "kg", bag_kg, bags, package)
                    ),
                )
            )

    def add_sand(category: str, key: Hashable, material: str) -> None:
        if rows := parcels.get(key):
            demand = total_demand(rows)
            volume = _ceil_2dp(demand)
            items.append(
                ShoppingListItem(
                    item_key=_item_key(category, key),
                    category=category,
                    material=material,
                    specification="Volume estimado com perdas",
                    quantity=volume,
                    unit="m³",
                    calculation=build_item_calculation(
                        rows,
                        f"Vendida a granel: {_fmt_trimmed_pt(demand, 4)} → {_fmt_num_pt(volume, 2)} m³,"
                        " arredondado para cima em 2 casas no total da obra",
                    ),
                )
            )

    def add_paint(key: Hashable, material: str) -> None:
        if rows := parcels.get(key):
            liters = total_demand(rows)
            packaging = format_paint_containers(*split_paint_containers(liters)) or None
            rounding = "Total da obra exibido com 1 casa decimal"
            if packaging:
                rounding += f"; o volume exato define a compra: {packaging}"
            items.append(
                ShoppingListItem(
                    item_key=_item_key("Pintura", key),
                    category="Pintura",
                    material=material,
                    specification=f"Volume estimado: {_fmt_num_pt(liters, 1)} L",
                    quantity=round(liters, 1),
                    unit="L",
                    packaging_note=packaging,
                    calculation=build_item_calculation(rows, rounding),
                )
            )

    # Category 1: Alvenaria
    for key in _variants(parcels, "blocks"):
        blocks = total_demand(parcels[key])
        count = _ceil_clean(blocks)
        items.append(
            ShoppingListItem(
                item_key=_item_key("Alvenaria", ("blocks", key[2])),
                category="Alvenaria",
                material=key[1],
                specification="Assentamento com margem de quebra",
                quantity=float(count),
                unit="un",
                calculation=build_item_calculation(
                    parcels[key],
                    f"{_fmt_trimmed_pt(blocks, 4)} → {_fmt_int_pt(count)} un,"
                    " arredondado para cima no total da obra",
                ),
            )
        )
    add_bags("Alvenaria", "masonry_cement", "Cimento Portland (assentamento)", CEMENT_BAG_KG)
    add_bags("Alvenaria", "masonry_lime", "Cal hidratada (assentamento)", LIME_BAG_KG)
    add_sand("Alvenaria", "masonry_sand", "Areia média lavada (assentamento)")

    # Category 2: Revestimento de Base
    base = "Revestimento de Base"
    add_bags(base, "plaster_cement", "Cimento Portland (chapisco/reboco/contrapiso)", CEMENT_BAG_KG)
    add_bags(base, "plaster_lime", "Cal hidratada (reboco/emboço)", LIME_BAG_KG)
    add_sand(base, "plaster_sand", "Areia lavada (revestimento de base)")

    # Category 3: Pisos e Azulejos
    for key in _variants(parcels, "tiles"):
        _, surface, pattern, box_area = key
        area = total_demand(parcels[key])
        boxes = _ceil_clean(area / box_area)
        reserve = sum(p.reserve_boxes for p in parcels[key])
        reserve_spec, reserve_text = "", None
        if reserve:
            reserve_spec = f" • inclui {_count_boxes(reserve)} de reserva"
            reserve_text = (
                f"{_count_boxes(boxes)} pelo cálculo, já com a perda + {_fmt_int_pt(reserve)} de reserva"
                f" técnica = {_count_boxes(boxes + reserve)}"
            )
        pattern_label = "Paginação diagonal" if pattern == "DIAGONAL" else "Paginação reta"
        items.append(
            ShoppingListItem(
                item_key=_item_key("Pisos e Azulejos", key),
                category="Pisos e Azulejos",
                material=TILE_MATERIALS[surface],
                specification=(
                    f"{pattern_label} • caixa de {_fmt_num_pt(box_area, 2)} m²{reserve_spec} "
                    f"({_fmt_num_pt(area, 2)} m² c/ perda)"
                ),
                quantity=float(boxes + reserve),
                unit="caixas",
                calculation=build_item_calculation(
                    parcels[key], describe_packages(area, "m²", box_area, boxes, "caixas"), reserve_text
                ),
            )
        )
    for key in _variants(parcels, "adhesive"):
        add_bags("Pisos e Azulejos", key, f"Argamassa colante {key[1]}", ADHESIVE_BAG_KG)
    if rows := parcels.get("grout"):
        grout_kg = total_demand(rows)
        kilos = _ceil_clean(grout_kg)
        packs = format_grout_packs(kilos)
        items.append(
            ShoppingListItem(
                item_key=_item_key("Pisos e Azulejos", "grout"),
                category="Pisos e Azulejos",
                material="Rejunte cimentício / acrílico",
                specification=f"Sacos de 5 kg e 1 kg (consumo estimado: {_fmt_num_pt(grout_kg, 1)} kg)",
                quantity=float(kilos),
                unit="kg",
                packaging_note=packs,
                calculation=build_item_calculation(
                    rows,
                    f"{_fmt_trimmed_pt(grout_kg, 4)} → {_fmt_int_pt(kilos)} kg,"
                    f" arredondado para cima no total da obra: {packs}",
                ),
            )
        )

    # Category 4: Pintura
    add_paint("sealer", "Selador / Fundo preparador")
    for key in _variants(parcels, "putty"):
        label = "Massa acrílica" if key[1] == "MASSA_ACRILICA" else "Massa corrida PVA"
        add_bags("Pintura", key, label, PUTTY_PAIL_KG, package="barricas")
    add_paint("paint", "Tinta acrílica / látex")

    for item in items:
        item.stage = STAGE_BY_CATEGORY[item.category]

    grouped: dict[str, list[ShoppingListItem]] = defaultdict(list)
    for item in items:
        grouped[item.category].append(item)

    categories = [
        ShoppingListCategoryGroup(category=cat, items=grouped[cat])
        for cat in CATEGORY_ORDER
        if grouped.get(cat)
    ]

    response = ShoppingListResponse(
        project_id=project.id,
        project_name=project.name,
        loss_override_pct=loss_override_pct,
        room_count=len(room_list),
        total_floor_area_m2=round(total_floor, 2),
        total_wall_area_m2=round(total_wall, 2),
        categories=categories,
        items=items,
        cement_note=_build_cement_note(parcels),
    )
    response.whatsapp_text = build_whatsapp_text(response)
    for group in categories:
        group_stage = STAGE_BY_CATEGORY[group.category]
        response.stages.append(
            ShoppingListStage(
                stage=group_stage,
                item_count=len(group.items),
                cement_hint=_build_cement_hint(parcels, group_stage),
                whatsapp_text=_only_stage(response, group_stage).whatsapp_text,
            )
        )
    return _only_stage(response, stage) if stage else response
