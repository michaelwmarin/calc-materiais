"""Calculation memory: how much each room adds to a shopping-list item, and why.

Every parcel follows `sum(base x consumption) x (1 + loss)`. Subtotals are the figures produced by
the calculation engine, so adding them up gives the item's exact demand before final rounding.
"""

from collections import defaultdict
from collections.abc import Hashable

from app.models.room import Room
from app.schemas.calculation import (
    CalculationParcel,
    CalculationTerm,
    ItemCalculation,
    PaintingConfig,
    RoomCalculationSummary,
    TilingConfig,
)
from app.services.calculator import BLOCK_SPECS, MORTAR_MIX_SPECS
from app.services.formatting import _fmt_num_pt, _fmt_trimmed_pt

# Demands of one material across the project, keyed by material (and variant, when it has one)
ParcelsByMaterial = dict[Hashable, list[CalculationParcel]]


def _term(
    label: str, area_m2: float, consumption: float, unit: str, detail: str | None = None
) -> CalculationTerm:
    """`detail` is the readable consumption; without it, `consumption` is shown as is."""
    # Two decimals, or up to four when the area really has them (partial wall tiling)
    exact_at_two = abs(area_m2 - round(area_m2, 2)) < 1e-6
    area_text = _fmt_num_pt(area_m2, 2) if exact_at_two else _fmt_trimmed_pt(area_m2, 4)
    expression = f"{area_text} m²"
    if detail is None:
        detail = f"{_fmt_trimmed_pt(consumption, 4)} {unit}/m²"
    if detail:
        expression += f" × {detail}"
    return CalculationTerm(
        label=label,
        base_quantity=area_m2,
        base_unit="m²",
        consumption=round(consumption, 8),
        consumption_unit=f"{unit}/m²",
        expression=expression,
    )


def _parcel(
    room: Room,
    terms: list[CalculationTerm],
    loss_pct: float,
    subtotal: float,
    unit: str,
    reserve_boxes: int,
) -> CalculationParcel:
    if len(terms) == 1:
        demand = terms[0].expression
    else:
        demand = "(" + " + ".join(f"{t.label}: {t.expression}" for t in terms) + ")"
    factor = _fmt_trimmed_pt(1.0 + loss_pct / 100.0, 4)
    return CalculationParcel(
        room_id=room.id,
        room_name=room.name,
        terms=terms,
        loss_pct=loss_pct,
        net_quantity=round(sum(t.base_quantity * t.consumption for t in terms), 6),
        subtotal=subtotal,
        unit=unit,
        formula=f"{demand} × {factor} = {_fmt_trimmed_pt(subtotal, 4)} {unit}",
        reserve_boxes=reserve_boxes,
    )


def add_room_parcels(parcels: ParcelsByMaterial, room: Room, calc: RoomCalculationSummary) -> None:
    """Append what one room demands of each material, skipping materials it does not use."""

    def add(
        key: Hashable,
        terms: list[CalculationTerm],
        loss_pct: float,
        subtotal: float,
        unit: str,
        reserve_boxes: int = 0,
    ) -> None:
        if subtotal > 0:
            parcels[key].append(_parcel(room, terms, loss_pct, subtotal, unit, reserve_boxes))

    if masonry := calc.masonry:
        area = masonry.net_wall_area_m2
        spec = BLOCK_SPECS[masonry.block_type]
        mix = MORTAR_MIX_SPECS[masonry.mortar_mix]

        def mortar(per_m3: float, unit: str) -> list[CalculationTerm]:
            volume = f"{_fmt_trimmed_pt(spec.mortar_m3_per_m2, 4)} m³/m²"
            detail = f"{volume} × {_fmt_trimmed_pt(per_m3, 4)} {unit}/m³"
            return [_term("Paredes", area, spec.mortar_m3_per_m2 * per_m3, unit, detail)]

        blocks = [_term("Paredes", area, spec.units_per_m2, "un")]
        add(("blocks", masonry.block_label, masonry.block_type), blocks, masonry.loss_pct, masonry.blocks_exact, "un")
        add("masonry_cement", mortar(mix.cement_kg_per_m3, "kg"), masonry.loss_pct, masonry.cement_kg, "kg")
        add("masonry_lime", mortar(mix.lime_kg_per_m3, "kg"), masonry.loss_pct, masonry.lime_kg, "kg")
        add("masonry_sand", mortar(mix.sand_m3_per_m3, "m³"), masonry.loss_pct, masonry.sand_m3, "m³")

    if plaster := calc.plaster:

        def layers(mix_field: str, unit: str) -> list[CalculationTerm]:
            terms = []
            for layer in plaster.layers:
                per_m3 = getattr(MORTAR_MIX_SPECS[layer.mix], mix_field)
                if per_m3 > 0:
                    detail = (
                        f"{_fmt_trimmed_pt(layer.thickness_mm, 2)} mm"
                        f" × {_fmt_trimmed_pt(per_m3, 4)} {unit}/m³"
                    )
                    consumption = layer.thickness_mm / 1000.0 * per_m3
                    terms.append(_term(layer.name, layer.area_m2, consumption, unit, detail))
            return terms

        add("plaster_cement", layers("cement_kg_per_m3", "kg"), plaster.loss_pct, plaster.cement_kg, "kg")
        add("plaster_lime", layers("lime_kg_per_m3", "kg"), plaster.loss_pct, plaster.lime_kg, "kg")
        add("plaster_sand", layers("sand_m3_per_m3", "m³"), plaster.loss_pct, plaster.sand_m3, "m³")

    if (tiling := calc.tiling) and tiling.net_area_m2 > 0:
        tiling_cfg = TilingConfig.model_validate(room.tiling_config or {})
        area = tiling.net_area_m2
        loss = tiling.loss_pct
        add(
            ("tiles", "FLOOR", tiling.laying_pattern, tiling.box_area_m2),
            [_term("Piso", tiling.floor_area_m2, 1.0, "m²", "")],
            loss,
            tiling.floor_area_with_loss_m2,
            "m²",
            tiling.floor_reserve_boxes,
        )
        add(
            ("tiles", "WALL", tiling.laying_pattern, tiling.wall_box_area_m2),
            [_term("Paredes", tiling.wall_area_m2, 1.0, "m²", "")],
            loss,
            tiling.wall_area_with_loss_m2,
            "m²",
            tiling.wall_reserve_boxes,
        )
        adhesive = [_term("Área revestida", area, tiling_cfg.adhesive_consumption_kg_m2, "kg")]
        add(("adhesive", tiling.adhesive_type), adhesive, loss, tiling.adhesive_kg, "kg")
        grout = [_term("Área revestida", area, tiling_cfg.grout_consumption_kg_m2, "kg")]
        add("grout", grout, loss, tiling.grout_kg, "kg")

    if (painting := calc.painting) and painting.paintable_area_m2 > 0:
        painting_cfg = PaintingConfig.model_validate(room.painting_config or {})
        area = painting.paintable_area_m2
        loss = painting.loss_pct

        def coated(coats: int, yield_m2_per_l: float) -> list[CalculationTerm]:
            detail = f"{coats} {'demão' if coats == 1 else 'demãos'} ÷ {_fmt_trimmed_pt(yield_m2_per_l, 4)} m²/L"
            return [_term("Área pintada", area, coats / yield_m2_per_l, "L", detail)]

        add("sealer", coated(1, painting_cfg.sealer_yield_m2_per_l), loss, painting.sealer_liters, "L")
        if painting.putty_type != "NENHUMA":
            putty = [_term("Área pintada", area, painting_cfg.putty_consumption_kg_m2, "kg")]
            add(("putty", painting.putty_type), putty, loss, painting.putty_kg, "kg")
        add("paint", coated(painting.coats, painting_cfg.paint_yield_m2_per_l), loss, painting.paint_liters, "L")


def new_parcels() -> ParcelsByMaterial:
    return defaultdict(list)


def total_demand(parcels: list[CalculationParcel]) -> float:
    # Plain addition on purpose: sum() compensates floats since Python 3.12, which flips ties such as
    # 1257.15 in the displayed decimals
    total = 0.0
    for parcel in parcels:
        total += parcel.subtotal
    return total


def build_item_calculation(
    parcels: list[CalculationParcel], rounding: str, reserve: str | None = None
) -> ItemCalculation:
    return ItemCalculation(
        net_quantity=round(sum(p.net_quantity for p in parcels), 6),
        unrounded_quantity=round(total_demand(parcels), 6),
        unit=parcels[0].unit,
        rounding=rounding,
        reserve=reserve,
        parcels=parcels,
    )


def describe_packages(total: float, unit: str, package_size: float, packages: int, name: str) -> str:
    """Explain the division into closed packages, e.g. `950,4 kg ÷ 50 kg = 19,008 → 20 sacos`."""
    ratio = _fmt_trimmed_pt(total / package_size, 4)
    size = _fmt_trimmed_pt(package_size, 4)
    return (
        f"{_fmt_trimmed_pt(total, 4)} {unit} ÷ {size} {unit} = {ratio}"
        f" → {_fmt_trimmed_pt(packages, 0)} {name}, arredondado para cima no total da obra"
    )
