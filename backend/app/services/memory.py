"""Calculation memory: how much each room adds to a shopping-list item, and why.

Every parcel follows `sum(base x consumption) x (1 + loss)`. Subtotals are the figures produced by
the calculation engine, so adding them up gives the item's exact demand before final rounding.
"""

from collections import defaultdict
from collections.abc import Hashable

from app.models.room import Room
from app.schemas.calculation import (
    BaseboardResult,
    BaseType,
    CalculationParcel,
    CalculationPart,
    CalculationTerm,
    DrywallWallResult,
    ExtrasConfig,
    ItemCalculation,
    PaintingConfig,
    PiecesResult,
    PlasterLayerResult,
    PlasterResult,
    RoomCalculationSummary,
    TilingConfig,
    WaterproofingResult,
    WaterproofingSystem,
)
from app.services.calculator import BLOCK_SPECS, SCREED_NAME, SCREED_WATER_L_PER_KG
from app.services.concrete import CONCRETE_WATER_L_PER_KG
from app.services.drywall import INNER_BOARD_SCREWS, WALL_FACES, WALL_GUIDES
from app.services.formatting import _fmt_measure_pt, _fmt_num_pt, _fmt_trimmed_pt
from app.services.mortar import MORTAR_MIX_SPECS

# Demands of one material across the project, keyed by material (and variant, when it has one)
ParcelsByMaterial = dict[Hashable, list[CalculationParcel]]

# Part of the `item_key` of the purchases: changing them orphans what was already recorded
WATERPROOFING_KEYS: dict[WaterproofingSystem, str] = {
    "ARGAMASSA_POLIMERICA": "polymer_mortar",
    "MANTA_ASFALTICA": "asphalt_sheet",
    "MEMBRANA_ACRILICA": "acrylic_membrane",
}

BASE_UNITS: dict[BaseType, str] = {"area": "m²", "linear": "m", "unit": "un", "volume": "m³"}


def make_term(
    label: str,
    base: float,
    consumption: float,
    unit: str,
    detail: str | None = None,
    base_type: BaseType = "area",
    base_text: str | None = None,
) -> CalculationTerm:
    """`detail` is the readable consumption; without it, `consumption` is shown as is.

    `base_text` replaces the base when it comes from a sum worth showing.
    """
    base_unit = BASE_UNITS[base_type]
    if base_text is None:
        base_text = _fmt_trimmed_pt(base, 4) if base_type == "unit" else _fmt_measure_pt(base)
        base_text += f" {base_unit}"
    expression = base_text
    if detail is None:
        detail = f"{_fmt_trimmed_pt(consumption, 4)} {unit}/{base_unit}"
    if detail:
        expression += f" × {detail}"
    return CalculationTerm(
        label=label,
        base_type=base_type,
        base_quantity=base,
        base_unit=base_unit,
        consumption=round(consumption, 8),
        consumption_unit=f"{unit}/{base_unit}",
        expression=expression,
    )


def _with_loss(terms: list[CalculationTerm], loss_pct: float) -> str:
    if len(terms) == 1:
        demand = terms[0].expression
    else:
        demand = "(" + " + ".join(f"{t.label}: {t.expression}" for t in terms) + ")"
    return f"{demand} × {_fmt_trimmed_pt(1.0 + loss_pct / 100.0, 4)}"


def _result(subtotal: float, unit: str) -> str:
    return f" = {_fmt_trimmed_pt(subtotal, 4)} {unit}"


def make_parcel(
    source: str,
    terms: list[CalculationTerm],
    loss_pct: float,
    subtotal: float,
    unit: str,
    *,
    room_id: str | None = None,
    reserve_boxes: int = 0,
) -> CalculationParcel:
    """`source` names the room or, without `room_id`, whatever else the demand comes from."""
    return CalculationParcel(
        room_id=room_id,
        room_name=source,
        terms=terms,
        loss_pct=loss_pct,
        net_quantity=round(sum(t.base_quantity * t.consumption for t in terms), 6),
        subtotal=subtotal,
        unit=unit,
        formula=_with_loss(terms, loss_pct) + _result(subtotal, unit),
        reserve_boxes=reserve_boxes,
    )


def _layer_term(layer: PlasterLayerResult, per_m3: float, unit: str) -> CalculationTerm:
    thickness = _fmt_trimmed_pt(layer.thickness_mm, 2)
    if layer.leveling_mm:
        base = _fmt_trimmed_pt(layer.thickness_mm - layer.leveling_mm, 2)
        thickness = f"({base} + {_fmt_trimmed_pt(layer.leveling_mm, 2)})"
    detail = f"{thickness} mm × {_fmt_trimmed_pt(per_m3, 4)} {unit}/m³"
    return make_term(layer.name, layer.area_m2, layer.thickness_mm / 1000.0 * per_m3, unit, detail)


def _plaster_parcel(
    room: Room, plaster: PlasterResult, mix_field: str, amount_field: str, unit: str
) -> CalculationParcel:
    """One material of the base coat, with the contrapiso apart from the mortars of the walls."""
    groups = []  # layers, their terms and how much they take
    for is_screed in (False, True):
        layers = [
            layer
            for layer in plaster.layers
            if (layer.name == SCREED_NAME) == is_screed and getattr(MORTAR_MIX_SPECS[layer.mix], mix_field) > 0
        ]
        if layers:
            terms = [_layer_term(la, getattr(MORTAR_MIX_SPECS[la.mix], mix_field), unit) for la in layers]
            groups.append((layers, terms, sum(getattr(layer, amount_field) for layer in layers)))

    loss_pct = groups[0][0][0].loss_pct if len(groups) == 1 else plaster.loss_pct
    subtotal = getattr(plaster, amount_field)
    all_terms = [term for _, terms, _ in groups for term in terms]
    parcel = make_parcel(room.name, all_terms, loss_pct, subtotal, unit, room_id=room.id)
    if len(groups) > 1:
        parcel.parts = [
            CalculationPart(
                label=" e ".join(layer.name for layer in layers),
                loss_pct=layers[0].loss_pct,
                subtotal=amount,
                formula=_with_loss(terms, layers[0].loss_pct) + _result(amount, unit),
            )
            for layers, terms, amount in groups
        ]
        if any(part.loss_pct != loss_pct for part in parcel.parts):
            demands = (_with_loss(terms, layers[0].loss_pct) for layers, terms, _ in groups)
            parcel.formula = " + ".join(demands) + _result(subtotal, unit)
    return parcel


def _perimeter_text(result: BaseboardResult | WaterproofingResult) -> str:
    text = f"{_fmt_measure_pt(result.perimeter_m)} m"
    if result.doors_width_m:
        text = f"({text} − {_fmt_measure_pt(result.doors_width_m)} m de portas)"
    return text


def _waterproofed_terms(
    result: WaterproofingResult, per_m2: float, unit: str, detail: str | None = None
) -> list[CalculationTerm]:
    """One product over the floor, the upturn and the extra area."""
    upturn = f"{_perimeter_text(result)} × {_fmt_measure_pt(result.upturn_height_m)} m"
    bases = (
        ("Piso", result.floor_area_m2, None),
        ("Subida nas paredes", result.upturn_area_m2, upturn),
        ("Área extra", result.extra_area_m2, None),
    )
    return [
        make_term(label, area, per_m2, unit, detail, base_text=text) for label, area, text in bases if area > 0
    ]


def _baseboard_term(baseboard: BaseboardResult) -> CalculationTerm:
    text = _perimeter_text(baseboard)
    return make_term("Perímetro", baseboard.net_length_m, 1.0, "m", "", "linear", text)


def _piece_terms(result: PiecesResult) -> list[CalculationTerm]:
    """Pieces sold by the meter: how many times the length of each."""
    terms = []
    for piece in result.pieces:
        length = f"{_fmt_measure_pt(piece.length_m)} m"
        if result.side_m:
            length = f"({_fmt_measure_pt(piece.opening_m)} + 2 × {_fmt_measure_pt(result.side_m)}) m"
        terms.append(make_term(piece.label, piece.quantity, piece.length_m, "m", length, "unit"))
    return terms


def _add_drywall_wall(parcels: ParcelsByMaterial, room: Room, wall: DrywallWallResult, source: str) -> None:
    """The same product as in the ceiling has the same key: it is bought, and rounded up, only once."""
    config = ExtrasConfig.model_validate(room.extras_config or {}).drywall_wall
    assert config  # what the result was calculated from

    def add(key: Hashable, term: CalculationTerm, subtotal: float, unit: str) -> None:
        if subtotal > 0:
            parcel = make_parcel(source, [term], wall.loss_pct, subtotal, unit, room_id=room.id)
            parcel.is_partition = True
            parcels[key].append(parcel)

    def over_wall(per_m2: float, unit: str, detail: str | None = None) -> CalculationTerm:
        return make_term("Parede", wall.area_m2, per_m2, unit, detail)

    def over_faces(per_m2: float, unit: str) -> CalculationTerm:
        return over_wall(WALL_FACES * per_m2, unit, f"{WALL_FACES} faces × {_fmt_trimmed_pt(per_m2, 4)} {unit}/m²")

    count, height = wall.studs_count, f"{_fmt_measure_pt(wall.height_m)} m"
    faces = f"{WALL_FACES} faces × {wall.boards_per_face} {'chapa' if wall.boards_per_face == 1 else 'chapas'}"
    boards = over_wall(WALL_FACES * wall.boards_per_face, "m²", faces)
    add(("drywall_board", wall.board_type, wall.board_size), boards, wall.boards_m2, "m²")
    guides = make_term("Extensão", wall.length_m, WALL_GUIDES, "m", f"{WALL_GUIDES} guias", "linear")
    add(("drywall_guide", wall.profile_mm, wall.profile_bar_m), guides, wall.guides_m, "m")
    studs = make_term("Montantes", count, wall.height_m, "m", height, "unit", f"{count} montantes")
    add(("drywall_stud", wall.profile_mm, wall.profile_bar_m), studs, wall.studs_m, "m")

    def along_studs(share: float, detail: str = "") -> CalculationTerm:
        per_m = f"{WALL_FACES} faces × {_fmt_trimmed_pt(config.screws_un_m, 4)} un/m{detail}"
        per_stud_m = WALL_FACES * config.screws_un_m * share
        text = f"({count} montantes × {height})"
        return make_term("Montantes", count * wall.height_m, per_stud_m, "un", per_m, "linear", text)

    if wall.boards_per_face == 1:
        add("drywall_screw", along_studs(1.0), wall.screws, "un")
    else:
        add("drywall_screw", along_studs(INNER_BOARD_SCREWS, " ÷ 3 na primeira chapa"), wall.screws, "un")
        add("drywall_long_screw", along_studs(1.0), wall.long_screws, "un")
    add("drywall_metal_screw", over_wall(config.metal_screws_un_m2, "un"), wall.metal_screws, "un")
    tape = "drywall_tape" if config.tape_type == "PAPEL" else "drywall_mesh_tape"
    add((tape, config.tape_roll_m), over_faces(config.tape_m_m2, "m"), wall.tape_m, "m")
    compound = over_faces(config.compound_kg_m2, "kg")
    add(("drywall_compound", config.compound_pail_kg), compound, wall.compound_kg, "kg")
    wool = ("drywall_insulation", config.insulation_type, config.insulation_roll_m2)
    add(wool, over_wall(1.0, "m²", ""), wall.insulation_m2, "m²")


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
            parcels[key].append(
                make_parcel(
                    room.name, terms, loss_pct, subtotal, unit, room_id=room.id, reserve_boxes=reserve_boxes
                )
            )

    if masonry := calc.masonry:
        area = masonry.net_wall_area_m2
        spec = BLOCK_SPECS[masonry.block_type]
        mix = MORTAR_MIX_SPECS[masonry.mortar_mix]

        def mortar(per_m3: float, unit: str) -> list[CalculationTerm]:
            volume = f"{_fmt_trimmed_pt(spec.mortar_m3_per_m2, 4)} m³/m²"
            detail = f"{volume} × {_fmt_trimmed_pt(per_m3, 4)} {unit}/m³"
            return [make_term("Paredes", area, spec.mortar_m3_per_m2 * per_m3, unit, detail)]

        blocks = [make_term("Paredes", area, spec.units_per_m2, "un")]
        add(("blocks", masonry.block_label, masonry.block_type), blocks, masonry.loss_pct, masonry.blocks_exact, "un")
        add("masonry_cement", mortar(mix.cement_kg_per_m3, "kg"), masonry.loss_pct, masonry.cement_kg, "kg")
        add("masonry_lime", mortar(mix.lime_kg_per_m3, "kg"), masonry.loss_pct, masonry.lime_kg, "kg")
        add("masonry_sand", mortar(mix.sand_m3_per_m3, "m³"), masonry.loss_pct, masonry.sand_m3, "m³")

    if plaster := calc.plaster:
        if plaster.cement_kg > 0:
            cement = _plaster_parcel(room, plaster, "cement_kg_per_m3", "cement_kg", "kg")
            cement.water_liters = sum(layer.water_liters for layer in plaster.layers)
            parcels["plaster_cement"].append(cement)
        if plaster.lime_kg > 0:
            parcels["plaster_lime"].append(_plaster_parcel(room, plaster, "lime_kg_per_m3", "lime_kg", "kg"))
        if plaster.sand_m3 > 0:
            parcels["plaster_sand"].append(_plaster_parcel(room, plaster, "sand_m3_per_m3", "sand_m3", "m³"))

    if (tiling := calc.tiling) and tiling.net_area_m2 > 0:
        tiling_cfg = TilingConfig.model_validate(room.tiling_config or {})
        area = tiling.net_area_m2
        loss = tiling.loss_pct
        add(
            ("tiles", "FLOOR", tiling.laying_pattern, tiling.box_area_m2),
            [make_term("Piso", tiling.floor_area_m2, 1.0, "m²", "")],
            loss,
            tiling.floor_area_with_loss_m2,
            "m²",
            tiling.floor_reserve_boxes,
        )
        add(
            ("tiles", "WALL", tiling.laying_pattern, tiling.wall_box_area_m2),
            [make_term("Paredes", tiling.wall_area_m2, 1.0, "m²", "")],
            loss,
            tiling.wall_area_with_loss_m2,
            "m²",
            tiling.wall_reserve_boxes,
        )
        adhesive = [make_term("Área revestida", area, tiling_cfg.adhesive_consumption_kg_m2, "kg")]
        add(("adhesive", tiling.adhesive_type), adhesive, loss, tiling.adhesive_kg, "kg")
        grout = [make_term("Área revestida", area, tiling_cfg.grout_consumption_kg_m2, "kg")]
        add("grout", grout, loss, tiling.grout_kg, "kg")

    if (painting := calc.painting) and painting.paintable_area_m2 > 0:
        painting_cfg = PaintingConfig.model_validate(room.painting_config or {})
        area = painting.paintable_area_m2
        loss = painting.loss_pct

        def coated(coats: int, yield_m2_per_l: float) -> list[CalculationTerm]:
            detail = f"{coats} {'demão' if coats == 1 else 'demãos'} ÷ {_fmt_trimmed_pt(yield_m2_per_l, 4)} m²/L"
            return [make_term("Área pintada", area, coats / yield_m2_per_l, "L", detail)]

        add("sealer", coated(1, painting_cfg.sealer_yield_m2_per_l), loss, painting.sealer_liters, "L")
        if painting.putty_type != "NENHUMA":
            putty = [make_term("Área pintada", area, painting_cfg.putty_consumption_kg_m2, "kg")]
            add(("putty", painting.putty_type), putty, loss, painting.putty_kg, "kg")
        add("paint", coated(painting.coats, painting_cfg.paint_yield_m2_per_l), loss, painting.paint_liters, "L")

    if proofing := calc.waterproofing:
        per_m2, unit, loss = proofing.consumption_per_m2, proofing.demand_unit, proofing.loss_pct
        detail = None
        if proofing.system == "MANTA_ASFALTICA":
            detail = f"{_fmt_trimmed_pt(per_m2, 4)} de sobreposição" if per_m2 > 1 else ""
        terms = _waterproofed_terms(proofing, per_m2, unit, detail)
        add((WATERPROOFING_KEYS[proofing.system], proofing.package_size), terms, loss, proofing.demand, unit)
        primer = _waterproofed_terms(proofing, proofing.primer_l_m2, "L")
        add("asphalt_primer", primer, loss, proofing.primer_liters, "L")
        if mesh := proofing.reinforcement:
            strip = f"{_perimeter_text(proofing)} × {_fmt_measure_pt(mesh.width_m)} m"
            areas = (
                ("Encontro piso-parede", mesh.strip_area_m2, strip), ("Ralos e cantos", mesh.extra_area_m2, None),
            )
            strips = [make_term(name, area, 1.0, "m²", "", base_text=text) for name, area, text in areas if area > 0]
            add(("reinforcement_mesh", mesh.roll_area_m2), strips, mesh.loss_pct, mesh.demand_m2, "m²")
        if layer := proofing.protection:
            mix = MORTAR_MIX_SPECS[layer.mix]
            cement, sand = _layer_term(layer, mix.cement_kg_per_m3, "kg"), _layer_term(layer, mix.sand_m3_per_m3, "m³")
            add("protection_cement", [cement], layer.loss_pct, layer.cement_kg, "kg")
            add("protection_sand", [sand], layer.loss_pct, layer.sand_m3, "m³")

    if ceiling := calc.drywall_ceiling:
        config = ExtrasConfig.model_validate(room.extras_config or {}).drywall_ceiling
        assert config  # what the result was calculated from
        loss = ceiling.loss_pct

        def over_ceiling(per_m2: float, unit: str, detail: str | None = None) -> list[CalculationTerm]:
            return [make_term("Teto", ceiling.ceiling_area_m2, per_m2, unit, detail)]

        boards = ("drywall_board", ceiling.board_type, ceiling.board_size)
        add(boards, over_ceiling(1.0, "m²", ""), loss, ceiling.boards_m2, "m²")
        add(
            ("drywall_perimeter", ceiling.perimeter_profile, ceiling.perimeter_bar_m),
            [make_term("Perímetro", ceiling.perimeter_m, 1.0, "m", "", "linear")],
            loss,
            ceiling.perimeter_length_m,
            "m",
        )
        add(("drywall_f530", ceiling.f530_bar_m), over_ceiling(config.f530_m_m2, "m"), loss, ceiling.f530_m, "m")
        add("drywall_hanger", over_ceiling(config.hangers_un_m2, "un"), loss, ceiling.hangers, "un")
        add("drywall_screw", over_ceiling(config.screws_un_m2, "un"), loss, ceiling.screws, "un")
        add(("drywall_tape", config.tape_roll_m), over_ceiling(config.tape_m_m2, "m"), loss, ceiling.tape_m, "m")
        compound = over_ceiling(config.compound_kg_m2, "kg")
        add(("drywall_compound", config.compound_pail_kg), compound, loss, ceiling.compound_kg, "kg")
        per_bar = config.f530_m_m2 / config.f530_bar_m * config.joiners_un_bar
        bars = f"{_fmt_trimmed_pt(config.f530_m_m2, 4)} m/m² ÷ {_fmt_measure_pt(config.f530_bar_m)} m por barra"
        joiners = over_ceiling(per_bar, "un", f"{bars} × {_fmt_trimmed_pt(config.joiners_un_bar, 4)} un")
        add("drywall_joiner", joiners, loss, ceiling.joiners, "un")
        add("drywall_metal_screw", over_ceiling(config.metal_screws_un_m2, "un"), loss, ceiling.metal_screws, "un")
        per_hanger = (
            f"{_fmt_trimmed_pt(config.hangers_un_m2, 4)} tirantes/m² × {_fmt_trimmed_pt(config.anchors_un_hanger, 4)} un"
        )
        anchors = over_ceiling(config.hangers_un_m2 * config.anchors_un_hanger, "un", per_hanger)
        add("drywall_anchor", anchors, loss, ceiling.anchors, "un")
        wool = ("drywall_insulation", config.insulation_type, config.insulation_roll_m2)
        add(wool, over_ceiling(1.0, "m²", ""), loss, ceiling.insulation_m2, "m²")

    if wall := calc.drywall_wall:
        # Told apart in the memory of what both use
        _add_drywall_wall(parcels, room, wall, f"{room.name} (parede)" if calc.drywall_ceiling else room.name)

    if finishes := calc.finishes:
        if baseboard := finishes.baseboard:
            size = (baseboard.bar_length_m,) if baseboard.unit == "BARRA" else ()
            add(
                ("baseboard", baseboard.unit, baseboard.height_cm, *size),
                [_baseboard_term(baseboard)],
                baseboard.loss_pct,
                baseboard.length_m,
                "m",
            )
        for name, result in (("threshold", finishes.threshold), ("sill", finishes.sill)):
            if result is None:
                continue
            loss = result.loss_pct
            if result.unit == "METRO":
                add((name, "METRO", result.depth_cm), _piece_terms(result), loss, result.length_m, "m")
                continue
            # Each length is a different piece to buy
            for length in dict.fromkeys(piece.length_m for piece in result.pieces):
                same = [piece for piece in result.pieces if piece.length_m == length]
                terms = [make_term(piece.label, piece.quantity, 1.0, "un", "", "unit") for piece in same]
                count = round(sum(piece.quantity for piece in same) * (1.0 + loss / 100.0), 6)
                add((name, "UN", result.depth_cm, length), terms, loss, count, "un")


def new_parcels() -> ParcelsByMaterial:
    return defaultdict(list)


def total_demand(parcels: list[CalculationParcel]) -> float:
    # Plain addition on purpose: sum() compensates floats since Python 3.12, which flips ties such as
    # 1257.15 in the displayed decimals
    total = 0.0
    for parcel in parcels:
        total += parcel.subtotal
    return total


def _describe_water(parcels: list[CalculationParcel]) -> str | None:
    liters = sum(parcel.water_liters for parcel in parcels)
    if not liters:
        return None
    if parcels[0].room_id is None:
        return (
            f"Água estimada do concreto: {_fmt_num_pt(liters, 1)} L na obra"
            f" ({_fmt_trimmed_pt(CONCRETE_WATER_L_PER_KG, 2)} L por kg de cimento, já com a perda)."
            " Só para referência: não entra na lista de compras."
        )
    return (
        f"Água estimada do contrapiso: {_fmt_num_pt(liters, 1)} L na obra"
        f" ({_fmt_trimmed_pt(SCREED_WATER_L_PER_KG, 2)} L por kg de cimento e cal, já com a perda)."
        " Só para referência: não entra na lista de compras."
    )


def _describe_bulking(parcels: list[CalculationParcel]) -> str | None:
    percentages = [parcel.sand_bulking_pct for parcel in parcels if parcel.sand_bulking_pct is not None]
    if not percentages:
        return None
    if any(percentages):
        start = "O inchamento informado aumenta só o volume da areia."
    else:
        start = "Inchamento da areia: 0%, o traço-base, sem correção."
    return f"{start} Areia úmida ocupa mais volume, conforme a umidade e a granulometria."


def _describe_drywall_wall(parcels: list[CalculationParcel]) -> str | None:
    if not any(parcel.is_partition for parcel in parcels):
        return None
    return (
        "Parede de drywall: estimativa de materiais com consumos de referência. Não substitui o projeto executivo,"
        " estrutural ou acústico."
    )


def build_item_calculation(
    parcels: list[CalculationParcel], rounding: str, reserve: str | None = None
) -> ItemCalculation:
    return ItemCalculation(
        net_quantity=round(sum(p.net_quantity for p in parcels), 6),
        unrounded_quantity=round(total_demand(parcels), 6),
        unit=parcels[0].unit,
        rounding=rounding,
        reserve=reserve,
        water_note=_describe_water(parcels),
        sand_note=_describe_bulking(parcels),
        estimate_note=_describe_drywall_wall(parcels),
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
