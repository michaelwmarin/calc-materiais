"""Aggregates room calculations into a consolidated shopping list by category."""

from collections import defaultdict
from collections.abc import Hashable, Iterable
import re
import unicodedata

from app.models.project import Project
from app.models.room import Room
from app.schemas.calculation import (
    BoardSize,
    BoardType,
    ConstructionStage,
    InsulationType,
    PerimeterProfile,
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
    format_grout_packs,
    format_paint_containers,
    paint_containers_volume,
    split_paint_containers,
)
from app.services.concrete import STRUCTURAL_NOTE, ready_mix_order
from app.services.drywall import BOARD_AREAS_M2
from app.services.elements import add_element_parcels, known_elements
from app.services.formatting import _fmt_int_pt, _fmt_measure_pt, _fmt_num_pt, _fmt_trimmed_pt
from app.services.memory import (
    ParcelsByMaterial,
    add_room_parcels,
    build_item_calculation,
    describe_packages,
    new_parcels,
    total_demand,
)
from app.services.roof import ROOF_NOTE, is_roof_key, roof_products
from app.services.rooms import calculate_stored_room
from app.services.rounding import _ceil_2dp, _ceil_clean
from app.services.stages import CEMENT_KEYS, STAGE_LABELS
from app.services.units import unit_text
from app.services.whatsapp import build_whatsapp_text

TILE_MATERIALS = {
    "FLOOR": "Revestimento de piso (cerâmica / porcelanato)",
    "WALL": "Revestimento de parede (cerâmica / porcelanato)",
}

BOARD_LABELS: dict[BoardType, str] = {
    "ST": "ST (standard)", "RU": "RU (resistente à umidade)", "RF": "RF (resistente ao fogo)",
}
BOARD_SIZE_TEXTS: dict[BoardSize, str] = {"120x180": "1,20 × 1,80 m", "120x240": "1,20 × 2,40 m"}
PERIMETER_LABELS: dict[PerimeterProfile, str] = {"TABICA": "Tabica", "CANTONEIRA": "Cantoneira"}
INSULATION_LABELS: dict[InsulationType, str] = {"VIDRO": "vidro", "PET": "PET", "ROCHA": "rocha"}
DEMAND_LABELS = {"m²": "área estimada", "m": "comprimento estimado"}


def _item_key(stage: ConstructionStage, key: Hashable) -> str:
    """Stable identity of a material, built from the calculation keys and never from the texts on screen.

    Variants bought apart (block, floor or wall, laying pattern, box size) have different keys.
    Purchases are linked to it: changing the format orphans what was already recorded.
    """
    parts = [stage, *(key if isinstance(key, tuple) else (key,))]
    return ":".join(map(_key_part, parts))


def _key_part(part: object) -> str:
    if isinstance(part, float):
        return repr(part)
    text = unicodedata.normalize("NFKD", str(part)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")


def _count_boxes(count: int) -> str:
    return f"{_fmt_int_pt(count)} {'caixa' if count == 1 else 'caixas'}"


def _describe_units(demand: float, count: int, unit: str = "un") -> str:
    name = unit_text(unit.split(" ")[0], count)
    return f"{_fmt_trimmed_pt(demand, 4)} → {_fmt_int_pt(count)} {name}, arredondado para cima no total da obra"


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
    by_label = {STAGE_LABELS[s].lower(): total_demand(rows) for s, key in CEMENT_KEYS.items() if (rows := parcels.get(key))}
    demands = by_label.values()
    if len(demands) < 2:
        return None
    by_stage = sum(_ceil_clean(kg / CEMENT_BAG_KG) for kg in demands)
    together = _ceil_clean(sum(demands) / CEMENT_BAG_KG)
    note = f"Cimento da obra inteira ({' + '.join(by_label)}): {_count_cement_bags(together)}"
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
            "categories": [g for g in shopping_list.categories if g.category == STAGE_LABELS[stage]],
            "items": [i for i in shopping_list.items if i.stage == stage],
            "cement_note": None,
            "structural_note": shopping_list.structural_note if stage == "CONCRETO" else None,
            "roof_note": shopping_list.roof_note if stage == "TELHADO" else None,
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
        calc = calculate_stored_room(room, loss_override_pct)
        total_floor += calc.geometry.floor_area_m2
        total_wall += calc.geometry.net_wall_area_m2

        add_room_parcels(parcels, room, calc)

    for element in known_elements(project):
        add_element_parcels(parcels, element, loss_override_pct)

    items: list[ShoppingListItem] = []

    def add_bags(
        stage: ConstructionStage, key: Hashable, material: str, bag_kg: float, package: str = "sacos"
    ) -> None:
        """Material bought in closed bags or pails, from a demand in kg."""
        if rows := parcels.get(key):
            kg = total_demand(rows)
            bags = _ceil_clean(kg / bag_kg)
            label = "Barrica/saco" if package == "barricas" else "Saco"
            items.append(
                ShoppingListItem(
                    item_key=_item_key(stage, key),
                    category=STAGE_LABELS[stage],
                    stage=stage,
                    material=material,
                    specification=f"{label} {bag_kg:.0f} kg (consumo estimado: {_fmt_num_pt(kg, 1)} kg)",
                    quantity=float(bags),
                    unit=f"{package} {bag_kg:.0f} kg",
                    calculation=build_item_calculation(
                        rows, describe_packages(kg, "kg", bag_kg, bags, package)
                    ),
                )
            )

    def add_sand(stage: ConstructionStage, key: Hashable, material: str) -> None:
        if rows := parcels.get(key):
            demand = total_demand(rows)
            volume = _ceil_2dp(demand)
            items.append(
                ShoppingListItem(
                    item_key=_item_key(stage, key),
                    category=STAGE_LABELS[stage],
                    stage=stage,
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

    def add_packages(
        stage: ConstructionStage,
        key: Hashable,
        material: str,
        package: str,
        size: float,
        unit: str,
        size_text: str | None = None,
    ) -> None:
        """Material bought in closed packages of any size: `package` in the singular, such as `rolo`.

        `size_text` replaces the size when it is read otherwise, as the two sides of a board.
        """
        if rows := parcels.get(key):
            demand = total_demand(rows)
            count = _ceil_clean(demand / size)
            size_text = size_text or f"{_fmt_trimmed_pt(size, 2)} {unit}"
            estimate = DEMAND_LABELS.get(unit, "consumo estimado")
            items.append(
                ShoppingListItem(
                    item_key=_item_key(stage, key),
                    category=STAGE_LABELS[stage],
                    stage=stage,
                    material=material,
                    specification=(
                        f"{package.capitalize()} de {size_text} ({estimate}: {_fmt_num_pt(demand, 1)} {unit})"
                    ),
                    quantity=float(count),
                    unit=f"{unit_text(package, 2)} {size_text}",
                    calculation=build_item_calculation(
                        rows, describe_packages(demand, unit, size, count, unit_text(package, count))
                    ),
                )
            )

    def add_units(
        stage: ConstructionStage, key: Hashable, material: str, specification: str, unit: str = "un"
    ) -> None:
        """Material counted one by one."""
        if rows := parcels.get(key):
            demand = total_demand(rows)
            count = _ceil_clean(demand)
            items.append(
                ShoppingListItem(
                    item_key=_item_key(stage, key),
                    category=STAGE_LABELS[stage],
                    stage=stage,
                    material=material,
                    specification=specification,
                    quantity=float(count),
                    unit=unit,
                    calculation=build_item_calculation(rows, _describe_units(demand, count, unit)),
                )
            )

    def add_measured(
        stage: ConstructionStage,
        key: tuple,
        material: str,
        specification: str = "Comprimento total, já com a perda",
        unit: str = "m",
    ) -> None:
        """Material sold by the meter or by the m²."""
        demand = total_demand(parcels[key])
        amount = _ceil_2dp(demand)
        rounding = (
            f"Vendido por {'metro' if unit == 'm' else unit}:"
            f" {_fmt_trimmed_pt(demand, 4)} → {_fmt_num_pt(amount, 2)} {unit},"
            " arredondado para cima em 2 casas no total da obra"
        )
        items.append(
            ShoppingListItem(
                item_key=_item_key(stage, key),
                category=STAGE_LABELS[stage],
                stage=stage,
                material=material,
                specification=specification,
                quantity=amount,
                unit=unit,
                calculation=build_item_calculation(parcels[key], rounding),
            )
        )

    def add_paint(key: Hashable, material: str, stage: ConstructionStage = "PINTURA") -> None:
        """Liquid bought in 18 L cans and 3.6 L gallons."""
        if rows := parcels.get(key):
            liters = total_demand(rows)
            containers = split_paint_containers(liters)
            packaging = format_paint_containers(*containers) or None
            rounding = "Total da obra exibido com 1 casa decimal"
            if packaging:
                rounding += f"; o volume exato define a compra: {packaging}"
            items.append(
                ShoppingListItem(
                    item_key=_item_key(stage, key),
                    category=STAGE_LABELS[stage],
                    stage=stage,
                    material=material,
                    specification=f"Volume estimado: {_fmt_num_pt(liters, 1)} L",
                    quantity=round(liters, 1),
                    unit="L",
                    packaging_note=packaging,
                    package_quantity=paint_containers_volume(*containers),
                    calculation=build_item_calculation(rows, rounding),
                )
            )

    # Concreto e Estrutura
    add_bags("CONCRETO", "concrete_cement", "Cimento Portland (concreto)", CEMENT_BAG_KG)
    add_sand("CONCRETO", "concrete_sand", "Areia média lavada (concreto)")
    add_sand("CONCRETO", "concrete_gravel", "Brita (concreto)")
    if rows := parcels.get("ready_mix"):
        demand = total_demand(rows)
        volume = ready_mix_order(demand)
        items.append(
            ShoppingListItem(
                item_key=_item_key("CONCRETO", "ready_mix"),
                category=STAGE_LABELS["CONCRETO"],
                stage="CONCRETO",
                material="Concreto usinado",
                specification=(
                    f"Volume estimado com perdas: {_fmt_num_pt(demand, 2)} m³ • resistência conforme o projeto"
                ),
                quantity=volume,
                unit="m³",
                calculation=build_item_calculation(
                    rows,
                    f"Pedido em passos de 0,5 m³: {_fmt_trimmed_pt(demand, 4)} → {_fmt_num_pt(volume, 1)} m³,"
                    " arredondado para cima no total da obra",
                ),
            )
        )

    # Alvenaria
    for key in _variants(parcels, "blocks"):
        blocks = total_demand(parcels[key])
        count = _ceil_clean(blocks)
        items.append(
            ShoppingListItem(
                item_key=_item_key("ALVENARIA", ("blocks", key[2])),
                category=STAGE_LABELS["ALVENARIA"],
                stage="ALVENARIA",
                material=key[1],
                specification="Assentamento com margem de quebra",
                quantity=float(count),
                unit="un",
                calculation=build_item_calculation(parcels[key], _describe_units(blocks, count)),
            )
        )
    add_bags("ALVENARIA", "masonry_cement", "Cimento Portland (assentamento)", CEMENT_BAG_KG)
    add_bags("ALVENARIA", "masonry_lime", "Cal hidratada (assentamento)", LIME_BAG_KG)
    add_sand("ALVENARIA", "masonry_sand", "Areia média lavada (assentamento)")

    # Telhado e Cobertura
    for key, product in roof_products([k for k in parcels if is_roof_key(k)]):
        if product.kind == "BAR":
            size_text = f"{_fmt_measure_pt(product.size)} m"
            add_packages("TELHADO", key, product.material, "barra", product.size, "m", size_text)
        elif product.kind == "UNIT":
            add_units("TELHADO", key, product.material, product.specification, product.unit)
        else:
            add_measured("TELHADO", key, product.material, product.specification, product.unit)

    # Revestimento de Base
    add_bags("REVESTIMENTO_BASE", "plaster_cement", "Cimento Portland (chapisco/reboco/contrapiso)", CEMENT_BAG_KG)
    add_bags("REVESTIMENTO_BASE", "plaster_lime", "Cal hidratada (reboco/emboço)", LIME_BAG_KG)
    add_sand("REVESTIMENTO_BASE", "plaster_sand", "Areia lavada (revestimento de base)")

    # Impermeabilização
    for prefix, material, package, unit in (
        ("polymer_mortar", "Argamassa polimérica flexível", "caixa", "kg"),
        ("asphalt_sheet", "Manta asfáltica", "rolo", "m²"),
        ("acrylic_membrane", "Membrana acrílica líquida", "balde", "kg"),
    ):
        for key in _variants(parcels, prefix):
            add_packages("IMPERMEABILIZACAO", key, material, package, key[1], unit)
    add_paint("asphalt_primer", "Primer asfáltico", "IMPERMEABILIZACAO")
    for key in _variants(parcels, "reinforcement_mesh"):
        add_packages("IMPERMEABILIZACAO", key, "Tela de reforço (poliéster/véu)", "rolo", key[1], "m²")
    add_bags("IMPERMEABILIZACAO", "protection_cement", "Cimento Portland (proteção mecânica)", CEMENT_BAG_KG)
    add_sand("IMPERMEABILIZACAO", "protection_sand", "Areia média lavada (proteção mecânica)")

    # Pisos e Azulejos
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
                item_key=_item_key("PISOS_AZULEJOS", key),
                category=STAGE_LABELS["PISOS_AZULEJOS"],
                stage="PISOS_AZULEJOS",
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
        add_bags("PISOS_AZULEJOS", key, f"Argamassa colante {key[1]}", ADHESIVE_BAG_KG)
    if rows := parcels.get("grout"):
        grout_kg = total_demand(rows)
        kilos = _ceil_clean(grout_kg)
        packs = format_grout_packs(kilos)
        items.append(
            ShoppingListItem(
                item_key=_item_key("PISOS_AZULEJOS", "grout"),
                category=STAGE_LABELS["PISOS_AZULEJOS"],
                stage="PISOS_AZULEJOS",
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

    # Forro e Drywall
    for key in _variants(parcels, "drywall_board"):
        _, board, size = key
        material = f"Chapa de drywall {BOARD_LABELS[board]}"
        add_packages(
            "FORRO_DRYWALL", key, material, "chapa", BOARD_AREAS_M2[size], "m²", BOARD_SIZE_TEXTS[size]
        )
    for key in _variants(parcels, "drywall_perimeter"):
        material = f"{PERIMETER_LABELS[key[1]]} para forro de drywall"
        add_packages("FORRO_DRYWALL", key, material, "barra", key[2], "m", f"{_fmt_measure_pt(key[2])} m")
    for key in _variants(parcels, "drywall_f530"):
        add_packages(
            "FORRO_DRYWALL", key, "Canaleta F530", "barra", key[1], "m", f"{_fmt_measure_pt(key[1])} m"
        )
    for prefix, name in (("drywall_guide", "Guia"), ("drywall_stud", "Montante")):
        for key in _variants(parcels, prefix):
            size_text = f"{_fmt_measure_pt(key[2])} m"
            add_packages("FORRO_DRYWALL", key, f"{name} de {key[1]} mm para drywall", "barra", key[2], "m", size_text)
    add_units("FORRO_DRYWALL", "drywall_hanger", "Tirante com regulador F530", "Conjuntos, já com a perda")
    for key, material in (
        ("drywall_joiner", "União F530"),
        ("drywall_anchor", "Bucha ou pino de fixação na laje"),
        ("drywall_screw", "Parafuso GN25 (chapa no perfil)"),
        ("drywall_long_screw", "Parafuso GN35 (segunda chapa no perfil)"),
        ("drywall_metal_screw", "Parafuso metal-metal (perfil no perfil)"),
    ):
        add_units("FORRO_DRYWALL", key, material, "Unidades, já com a perda")
    for prefix, material in (
        ("drywall_tape", "Fita para juntas de drywall"), ("drywall_mesh_tape", "Fita telada para juntas de drywall"),
    ):
        for key in _variants(parcels, prefix):
            add_packages("FORRO_DRYWALL", key, material, "rolo", key[1], "m")
    for key in _variants(parcels, "drywall_compound"):
        add_packages("FORRO_DRYWALL", key, "Massa para juntas de drywall", "balde", key[1], "kg")
    for key in _variants(parcels, "drywall_insulation"):
        add_packages("FORRO_DRYWALL", key, f"Lã de {INSULATION_LABELS[key[1]]} para drywall", "rolo", key[2], "m²")

    # Rodapés, Soleiras e Peitoris
    for key in _variants(parcels, "baseboard"):
        material = f"Rodapé de {_fmt_trimmed_pt(key[2], 2)} cm de altura"
        if key[1] == "METRO":
            add_measured("RODAPES_SOLEIRAS", key, material)
            continue
        demand, bar = total_demand(parcels[key]), key[3]
        bars = _ceil_clean(demand / bar)
        items.append(
            ShoppingListItem(
                item_key=_item_key("RODAPES_SOLEIRAS", key),
                category=STAGE_LABELS["RODAPES_SOLEIRAS"],
                stage="RODAPES_SOLEIRAS",
                material=material,
                specification=(
                    f"Barra de {_fmt_measure_pt(bar)} m (comprimento estimado: {_fmt_num_pt(demand, 2)} m)"
                ),
                quantity=float(bars),
                unit=f"barras {_fmt_measure_pt(bar)} m",
                calculation=build_item_calculation(
                    parcels[key], describe_packages(demand, "m", bar, bars, "barras")
                ),
            )
        )
    for prefix, name, detail in (
        ("threshold", "Soleira", "Uma peça por porta"),
        ("sill", "Peitoril", "Uma peça por janela, já com as sobras laterais"),
    ):
        for key in _variants(parcels, prefix):
            depth = f"{_fmt_trimmed_pt(key[2], 2)} cm"
            if key[1] == "METRO":
                add_measured("RODAPES_SOLEIRAS", key, f"{name} de {depth} de largura")
                continue
            add_units("RODAPES_SOLEIRAS", key, f"{name} de {_fmt_measure_pt(key[3])} m × {depth}", detail)

    # Pintura
    add_paint("sealer", "Selador / Fundo preparador")
    for key in _variants(parcels, "putty"):
        label = "Massa acrílica" if key[1] == "MASSA_ACRILICA" else "Massa corrida PVA"
        add_bags("PINTURA", key, label, PUTTY_PAIL_KG, package="barricas")
    add_paint("paint", "Tinta acrílica / látex")

    by_stage: dict[ConstructionStage | None, list[ShoppingListItem]] = defaultdict(list)
    for item in items:
        by_stage[item.stage].append(item)
    categories = [
        ShoppingListCategoryGroup(category=label, items=by_stage[code])
        for code, label in STAGE_LABELS.items()
        if code in by_stage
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
        structural_note=STRUCTURAL_NOTE if "CONCRETO" in by_stage else None,
        roof_note=ROOF_NOTE if "TELHADO" in by_stage else None,
    )
    response.whatsapp_text = build_whatsapp_text(response)
    response.stages = [
        ShoppingListStage(
            stage=code,
            item_count=len(by_stage[code]),
            cement_hint=_build_cement_hint(parcels, code),
            whatsapp_text=_only_stage(response, code).whatsapp_text,
        )
        for code in STAGE_LABELS
        if code in by_stage
    ]
    return _only_stage(response, stage) if stage else response
