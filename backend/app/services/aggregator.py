"""Aggregates room calculations into a consolidated shopping list by category."""

from collections import defaultdict
from typing import Iterable

from app.models.project import Project
from app.models.room import Room
from app.schemas.calculation import (
    ShoppingListCategoryGroup,
    ShoppingListItem,
    ShoppingListResponse,
)
from app.services.calculator import (
    ADHESIVE_BAG_KG,
    CEMENT_BAG_KG,
    LIME_BAG_KG,
    PUTTY_PAIL_KG,
    _ceil_clean,
    calculate_room,
    format_paint_containers,
    split_paint_containers,
)
from app.services.formatting import _fmt_num_pt

CATEGORY_ORDER = [
    "Alvenaria",
    "Revestimento de Base",
    "Pisos e Azulejos",
    "Pintura",
]


def build_shopping_list(
    project: Project,
    rooms: Iterable[Room],
    loss_override_pct: float | None = None,
) -> ShoppingListResponse:
    """Sum material demands across all rooms of a project and compute optimal packaging."""
    room_list = list(rooms)
    total_floor = 0.0
    total_wall = 0.0

    # Masonry accumulators
    blocks_by_label: dict[str, float] = defaultdict(float)
    masonry_cement_kg = 0.0
    masonry_sand_m3 = 0.0
    masonry_lime_kg = 0.0

    # Plaster accumulators
    plaster_cement_kg = 0.0
    plaster_sand_m3 = 0.0
    plaster_lime_kg = 0.0

    # Tiling accumulators
    tiling_boxes_by_spec: dict[tuple[str, float], tuple[float, int]] = {}
    adhesive_kg_by_type: dict[str, float] = defaultdict(float)
    total_grout_kg = 0.0

    # Painting accumulators
    total_sealer_liters = 0.0
    putty_kg_by_type: dict[str, float] = defaultdict(float)
    total_paint_liters = 0.0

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

        if calc.masonry:
            blocks_by_label[calc.masonry.block_label] += calc.masonry.blocks_exact
            masonry_cement_kg += calc.masonry.cement_kg
            masonry_sand_m3 += calc.masonry.sand_m3
            masonry_lime_kg += calc.masonry.lime_kg

        if calc.plaster:
            plaster_cement_kg += calc.plaster.cement_kg
            plaster_sand_m3 += calc.plaster.sand_m3
            plaster_lime_kg += calc.plaster.lime_kg

        if calc.tiling and calc.tiling.net_area_m2 > 0:
            key = (calc.tiling.laying_pattern, calc.tiling.box_area_m2)
            prev_area, prev_boxes = tiling_boxes_by_spec.get(key, (0.0, 0))
            tiling_boxes_by_spec[key] = (
                prev_area + calc.tiling.area_with_loss_m2,
                prev_boxes + calc.tiling.boxes_count,
            )
            adhesive_kg_by_type[calc.tiling.adhesive_type] += calc.tiling.adhesive_kg
            total_grout_kg += calc.tiling.grout_kg

        if calc.painting and calc.painting.paintable_area_m2 > 0:
            total_sealer_liters += calc.painting.sealer_liters
            if calc.painting.putty_type != "NENHUMA" and calc.painting.putty_kg > 0:
                putty_kg_by_type[calc.painting.putty_type] += calc.painting.putty_kg
            total_paint_liters += calc.painting.paint_liters

    items: list[ShoppingListItem] = []

    # Category 1: Alvenaria
    for label, qty in sorted(blocks_by_label.items()):
        if qty > 0:
            items.append(
                ShoppingListItem(
                    category="Alvenaria",
                    material=label,
                    specification="Assentamento com margem de quebra",
                    quantity=float(_ceil_clean(qty)),
                    unit="un",
                )
            )
    if masonry_cement_kg > 0:
        bags = _ceil_clean(masonry_cement_kg / CEMENT_BAG_KG)
        items.append(
            ShoppingListItem(
                category="Alvenaria",
                material="Cimento Portland (assentamento)",
                specification=f"Saco 50 kg (consumo estimado: {_fmt_num_pt(masonry_cement_kg, 1)} kg)",
                quantity=float(bags),
                unit="sacos 50 kg",
            )
        )
    if masonry_lime_kg > 0:
        bags = _ceil_clean(masonry_lime_kg / LIME_BAG_KG)
        items.append(
            ShoppingListItem(
                category="Alvenaria",
                material="Cal hidratada (assentamento)",
                specification=f"Saco 20 kg (consumo estimado: {_fmt_num_pt(masonry_lime_kg, 1)} kg)",
                quantity=float(bags),
                unit="sacos 20 kg",
            )
        )
    if masonry_sand_m3 > 0:
        items.append(
            ShoppingListItem(
                category="Alvenaria",
                material="Areia média lavada (assentamento)",
                specification="Volume estimado com perdas",
                quantity=round(masonry_sand_m3, 2),
                unit="m³",
            )
        )

    # Category 2: Revestimento de Base
    if plaster_cement_kg > 0:
        bags = _ceil_clean(plaster_cement_kg / CEMENT_BAG_KG)
        items.append(
            ShoppingListItem(
                category="Revestimento de Base",
                material="Cimento Portland (chapisco/reboco/contrapiso)",
                specification=f"Saco 50 kg (consumo estimado: {_fmt_num_pt(plaster_cement_kg, 1)} kg)",
                quantity=float(bags),
                unit="sacos 50 kg",
            )
        )
    if plaster_lime_kg > 0:
        bags = _ceil_clean(plaster_lime_kg / LIME_BAG_KG)
        items.append(
            ShoppingListItem(
                category="Revestimento de Base",
                material="Cal hidratada (reboco/emboço)",
                specification=f"Saco 20 kg (consumo estimado: {_fmt_num_pt(plaster_lime_kg, 1)} kg)",
                quantity=float(bags),
                unit="sacos 20 kg",
            )
        )
    if plaster_sand_m3 > 0:
        items.append(
            ShoppingListItem(
                category="Revestimento de Base",
                material="Areia lavada (revestimento de base)",
                specification="Volume estimado com perdas",
                quantity=round(plaster_sand_m3, 2),
                unit="m³",
            )
        )

    # Category 3: Pisos e Azulejos
    for (pattern, box_area), (total_area, boxes_sum) in sorted(tiling_boxes_by_spec.items()):
        total_boxes = _ceil_clean(total_area / box_area) if total_area > 0 else boxes_sum
        pattern_label = "Paginação diagonal" if pattern == "DIAGONAL" else "Paginação reta"
        items.append(
            ShoppingListItem(
                category="Pisos e Azulejos",
                material="Revestimento cerâmico / porcelanato",
                specification=(
                    f"{pattern_label} • caixa de {_fmt_num_pt(box_area, 2)} m² "
                    f"({_fmt_num_pt(total_area, 2)} m² c/ perda)"
                ),
                quantity=float(total_boxes),
                unit="caixas",
            )
        )
    for adhesive_type, kg in sorted(adhesive_kg_by_type.items()):
        if kg > 0:
            bags = _ceil_clean(kg / ADHESIVE_BAG_KG)
            items.append(
                ShoppingListItem(
                    category="Pisos e Azulejos",
                    material=f"Argamassa colante {adhesive_type}",
                    specification=f"Saco 20 kg (consumo estimado: {_fmt_num_pt(kg, 1)} kg)",
                    quantity=float(bags),
                    unit="sacos 20 kg",
                )
            )
    if total_grout_kg > 0:
        items.append(
            ShoppingListItem(
                category="Pisos e Azulejos",
                material="Rejunte cimentício / acrílico",
                specification="Embalagem de 1 kg ou 5 kg",
                quantity=float(_ceil_clean(total_grout_kg)),
                unit="kg",
            )
        )

    # Category 4: Pintura
    if total_sealer_liters > 0:
        cans, gallons = split_paint_containers(total_sealer_liters)
        items.append(
            ShoppingListItem(
                category="Pintura",
                material="Selador / Fundo preparador",
                specification=f"Volume estimado: {_fmt_num_pt(total_sealer_liters, 1)} L",
                quantity=round(total_sealer_liters, 1),
                unit="L",
                packaging_note=format_paint_containers(cans, gallons) or None,
            )
        )
    for putty_type, kg in sorted(putty_kg_by_type.items()):
        if kg > 0:
            pails = _ceil_clean(kg / PUTTY_PAIL_KG)
            label = "Massa acrílica" if putty_type == "MASSA_ACRILICA" else "Massa corrida PVA"
            items.append(
                ShoppingListItem(
                    category="Pintura",
                    material=label,
                    specification=f"Barrica/saco 25 kg (consumo estimado: {_fmt_num_pt(kg, 1)} kg)",
                    quantity=float(pails),
                    unit="barricas 25 kg",
                )
            )
    if total_paint_liters > 0:
        cans, gallons = split_paint_containers(total_paint_liters)
        items.append(
            ShoppingListItem(
                category="Pintura",
                material="Tinta acrílica / látex",
                specification=f"Volume estimado: {_fmt_num_pt(total_paint_liters, 1)} L",
                quantity=round(total_paint_liters, 1),
                unit="L",
                packaging_note=format_paint_containers(cans, gallons) or None,
            )
        )

    grouped: dict[str, list[ShoppingListItem]] = defaultdict(list)
    for item in items:
        grouped[item.category].append(item)

    categories = [
        ShoppingListCategoryGroup(category=cat, items=grouped[cat])
        for cat in CATEGORY_ORDER
        if grouped.get(cat)
    ]

    return ShoppingListResponse(
        project_id=project.id,
        project_name=project.name,
        loss_override_pct=loss_override_pct,
        room_count=len(room_list),
        total_floor_area_m2=round(total_floor, 2),
        total_wall_area_m2=round(total_wall, 2),
        categories=categories,
        items=items,
    )
