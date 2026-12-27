"""Tests for project shopping-list aggregation and ready-to-clone templates."""

import csv
import io
import math
from types import SimpleNamespace

import pytest

from app.models.project import Project
from app.models.room import Room
from app.services import aggregator, exporter
from app.services.aggregator import build_shopping_list
from app.services.calculator import calculate_room
from app.services.templates import PROJECT_TEMPLATES, list_templates

FLOOR_TILES = "Revestimento de piso (cerâmica / porcelanato)"
WALL_TILES = "Revestimento de parede (cerâmica / porcelanato)"


def test_all_three_templates_aggregate_cleanly() -> None:
    templates = list_templates()
    assert len(templates) == 3
    names = {t["name"] for t in templates}
    assert names == {
        "Reforma de Banheiro",
        "Pintura de Apartamento 2 Quartos",
        "Construção de Muro 20m",
    }

    for slug, tpl in PROJECT_TEMPLATES.items():
        project = Project(id=f"proj-{slug}", owner_id="u1", name=tpl["name"], usage_type=tpl["usage_type"])
        rooms = [
            Room(
                id=f"room-{idx}",
                project_id=project.id,
                name=r["name"],
                surface_type=r.get("surface_type", "AMBIENTE"),
                width_m=r.get("width_m", 0.0),
                length_m=r.get("length_m", 1.0),
                ceiling_height_m=r.get("ceiling_height_m", 2.7),
                openings_area_m2=r.get("openings_area_m2", 0.0),
                masonry_config=r.get("masonry_config"),
                plaster_config=r.get("plaster_config"),
                tiling_config=r.get("tiling_config"),
                painting_config=r.get("painting_config"),
            )
            for idx, r in enumerate(tpl["rooms"])
        ]
        shopping = build_shopping_list(project, rooms)
        assert shopping.room_count == len(rooms)
        assert len(shopping.items) > 0
        assert len(shopping.categories) > 0


def test_loss_override_increases_consolidated_quantities() -> None:
    tpl = PROJECT_TEMPLATES["construcao-muro-20m"]
    project = Project(id="p-muro", owner_id="u1", name=tpl["name"], usage_type=tpl["usage_type"])
    r = tpl["rooms"][0]
    room = Room(
        id="r-muro",
        project_id=project.id,
        name=r["name"],
        surface_type=r["surface_type"],
        width_m=r["width_m"],
        length_m=r["length_m"],
        ceiling_height_m=r["ceiling_height_m"],
        openings_area_m2=r["openings_area_m2"],
        masonry_config=r["masonry_config"],
        plaster_config=r["plaster_config"],
        painting_config=r["painting_config"],
    )

    low = build_shopping_list(project, [room], loss_override_pct=5.0)
    high = build_shopping_list(project, [room], loss_override_pct=25.0)

    low_blocks = next(i.quantity for i in low.items if "Bloco de concreto" in i.material)
    high_blocks = next(i.quantity for i in high.items if "Bloco de concreto" in i.material)
    assert high_blocks > low_blocks


@pytest.fixture()
def large_project() -> tuple[Project, list[Room]]:
    """Wall big enough to exercise thousands separators, plus a tiled room."""
    project = Project(id="p-pt", owner_id="u1", name="Obra PT-BR", usage_type="RESIDENCIAL")
    wall = Room(
        id="r-wall",
        project_id=project.id,
        name="Muro",
        surface_type="MURO",
        width_m=0.14,
        length_m=100.0,
        ceiling_height_m=3.0,
        openings_area_m2=0.0,
        masonry_config={
            "enabled": True,
            "block_type": "CERAMICO_9x19x19",
            "mortar_mix": "1:6",
            "loss_pct": 10.0,
        },
        painting_config={
            "enabled": True,
            "include_walls": True,
            "include_ceiling": False,
            "wall_faces": 1,
            "coats": 2,
            "include_sealer": True,
            "sealer_yield_m2_per_l": 10.0,
            "putty_type": "NENHUMA",
            "paint_yield_m2_per_l": 10.0,
            "loss_pct": 0.0,
        },
    )
    room = Room(
        id="r-room",
        project_id=project.id,
        name="Sala",
        surface_type="AMBIENTE",
        width_m=4.0,
        length_m=4.0,
        ceiling_height_m=2.8,
        openings_area_m2=3.2,
        tiling_config={
            "enabled": True,
            "floor_enabled": True,
            "wall_enabled": False,
            "laying_pattern": "RETO",
            "loss_pct": 10.0,
            "box_area_m2": 2.0,
        },
    )
    return project, [wall, room]


def test_specifications_use_pt_br_formatting(large_project: tuple[Project, list[Room]]) -> None:
    items = {i.material: i for i in build_shopping_list(*large_project).items}

    # 300 m² * 0.012 * 1.10 * 240 kg/m³ = 950.4 kg
    assert "950,4 kg" in items["Cimento Portland (assentamento)"].specification
    assert (
        "caixa de 2,00 m² (17,60 m² c/ perda)"
        in items[FLOOR_TILES].specification
    )
    paint = items["Tinta acrílica / látex"]
    assert paint.specification == "Volume estimado: 60,0 L"
    assert paint.packaging_note == "3 latas de 18 L + 2 galões de 3,6 L"
    sealer = items["Selador / Fundo preparador"]
    assert sealer.packaging_note == "2 latas de 18 L"  # 30 L -> 1 can + 4 gallons


def test_csv_quantities_stay_numeric_for_excel(large_project: tuple[Project, list[Room]]) -> None:
    project, rooms = large_project
    content = exporter.export_shopping_list_csv(
        project, build_shopping_list(project, rooms, loss_override_pct=12.5)
    )
    assert content.startswith(b"\xef\xbb\xbf")
    rows = list(csv.reader(io.StringIO(content.decode("utf-8-sig")), delimiter=";"))
    assert ["Perda global aplicada (%)", "12,5%"] in rows
    by_material = {r[1]: r for r in rows if len(r) == 6}

    assert by_material["Bloco cerâmico 9x19x19 cm"][3] == "8438"  # no thousands separator
    assert by_material["Tinta acrílica / látex"][3] == "67,5"
    assert by_material["Cimento Portland (assentamento)"][2].endswith("972,0 kg)")


def test_pdf_texts_use_pt_br_formatting(
    large_project: tuple[Project, list[Room]], monkeypatch: pytest.MonkeyPatch
) -> None:
    texts: list[str] = []
    real_paragraph = exporter.Paragraph

    def _recording_paragraph(text, *args, **kwargs):
        texts.append(text)
        return real_paragraph(text, *args, **kwargs)

    monkeypatch.setattr(exporter, "Paragraph", _recording_paragraph)
    project, rooms = large_project
    pdf = exporter.export_shopping_list_pdf(project, rooms, build_shopping_list(project, rooms))

    assert pdf.startswith(b"%PDF-")
    assert "4,00 × 4,00 × PD 2,80" in texts
    assert "Comp. 100,00 × Alt. 3,00" in texts
    assert "3,20" in texts
    assert "8.250" in texts
    assert "Volume estimado: 60,0 L — <b>3 latas de 18 L + 2 galões de 3,6 L</b>" in texts
    assert any("Emitido em" in t and t.endswith(" BRT") for t in texts)


def _next_float(value: float) -> float:
    return math.nextafter(value, math.inf)


def _shopping_quantities(monkeypatch: pytest.MonkeyPatch, noise) -> dict[str, float]:
    """Aggregate one stubbed room whose demands are exact package multiples plus noise."""
    calc = SimpleNamespace(
        geometry=SimpleNamespace(floor_area_m2=0.0, net_wall_area_m2=0.0),
        masonry=SimpleNamespace(
            block_type="CERAMICO_9x19x19", mortar_mix="1:2:8", loss_pct=10.0, net_wall_area_m2=10.0,
            block_label="Bloco", blocks_exact=noise(50.0), sand_m3=0.0,
            cement_kg=noise(150.0), lime_kg=noise(60.0),
        ),
        plaster=SimpleNamespace(layers=[], loss_pct=10.0, sand_m3=0.0, cement_kg=noise(200.0), lime_kg=noise(80.0)),
        tiling=SimpleNamespace(
            loss_pct=10.0, net_area_m2=25.0, floor_area_m2=20.0, wall_area_m2=5.0, laying_pattern="RETO",
            box_area_m2=2.0, wall_box_area_m2=1.0, floor_reserve_boxes=0, wall_reserve_boxes=0,
            floor_area_with_loss_m2=noise(22.0), wall_area_with_loss_m2=noise(6.0), adhesive_type="AC-I",
            adhesive_kg=noise(100.0), grout_kg=noise(7.0),
        ),
        painting=SimpleNamespace(
            loss_pct=0.0, coats=2, paintable_area_m2=10.0, sealer_liters=0.0, paint_liters=0.0,
            putty_type="MASSA_CORRIDA", putty_kg=noise(75.0),
        ),
        finishes=None,
        waterproofing=None,
        drywall_ceiling=None,
        drywall_wall=None,
    )
    monkeypatch.setattr(aggregator, "calculate_stored_room", lambda *_: calc)
    room = Room(id="r", project_id="p", name="R", surface_type="AMBIENTE")
    project = Project(id="p", owner_id="u1", name="Obra", usage_type="RESIDENCIAL")
    return {i.material: i.quantity for i in build_shopping_list(project, [room]).items}


PACKAGED_MATERIALS = {
    "Bloco": 50,
    "Cimento Portland (assentamento)": 3,
    "Cal hidratada (assentamento)": 3,
    "Cimento Portland (chapisco/reboco/contrapiso)": 4,
    "Cal hidratada (reboco/emboço)": 4,
    FLOOR_TILES: 11,
    WALL_TILES: 6,
    "Argamassa colante AC-I": 5,
    "Rejunte cimentício / acrílico": 7,
    "Massa corrida PVA": 3,
}


@pytest.mark.parametrize(
    "noise", [lambda v: v, lambda v: v + 1e-12, _next_float], ids=["exact", "1e-12", "next-float"]
)
def test_float_noise_does_not_add_a_package(monkeypatch: pytest.MonkeyPatch, noise) -> None:
    quantities = _shopping_quantities(monkeypatch, noise)
    assert {m: quantities[m] for m in PACKAGED_MATERIALS} == PACKAGED_MATERIALS


def test_real_excess_still_adds_a_package(monkeypatch: pytest.MonkeyPatch) -> None:
    quantities = _shopping_quantities(monkeypatch, lambda v: v + 0.01)
    assert {m: quantities[m] for m in PACKAGED_MATERIALS} == {
        m: q + 1 for m, q in PACKAGED_MATERIALS.items()
    }


def test_tile_boxes_with_real_room_dimensions() -> None:
    assert math.ceil(4.2 / 1.4) == 4  # the noise being guarded against
    room = Room(
        id="r", project_id="p", name="Lavabo", surface_type="AMBIENTE",
        width_m=2.0, length_m=2.0, ceiling_height_m=2.7, openings_area_m2=0.0,
        tiling_config={
            "enabled": True, "floor_enabled": True, "wall_enabled": False,
            "laying_pattern": "RETO", "loss_pct": 5.0, "box_area_m2": 1.4,
        },
    )
    project = Project(id="p", owner_id="u1", name="Obra", usage_type="RESIDENCIAL")
    items = {i.material: i.quantity for i in build_shopping_list(project, [room]).items}
    assert items[FLOOR_TILES] == 3


def _masonry_room(idx: int, **config) -> Room:
    return Room(
        id=f"r{idx}", project_id="p", name=f"Quarto {idx}", surface_type="AMBIENTE",
        width_m=3.01, length_m=3.01, ceiling_height_m=2.7, openings_area_m2=0.0,
        masonry_config={"enabled": True, "block_type": "CERAMICO_9x19x19", "loss_pct": 10.0, **config},
    )


def test_blocks_are_rounded_once_for_the_whole_project() -> None:
    project = Project(id="p", owner_id="u1", name="Obra", usage_type="RESIDENCIAL")
    rooms = [_masonry_room(i) for i in range(10)]
    items = {i.material: i.quantity for i in build_shopping_list(project, rooms).items}
    # 10 * 894.025 = 8940.25 -> 8941 (rounding each room first would give 10 * 895 = 8950)
    assert items["Bloco cerâmico 9x19x19 cm"] == 8941


def test_each_block_type_is_rounded_on_its_own() -> None:
    project = Project(id="p", owner_id="u1", name="Obra", usage_type="RESIDENCIAL")
    rooms = [_masonry_room(i) for i in range(2)]
    rooms += [_masonry_room(i, block_type="CONCRETO_14x19x39") for i in range(2, 5)]
    items = {i.material: i.quantity for i in build_shopping_list(project, rooms).items}
    assert items["Bloco cerâmico 9x19x19 cm"] == 1789  # 2 * 894.025 = 1788.05
    assert items["Bloco de concreto 14x19x39 cm"] == 1342  # 3 * 447.0125 = 1341.0375


CSV_HEADER = ["Categoria", "Material", "Especificação", "Quantidade", "Unidade", "Embalagem sugerida"]


def test_calculation_memory_keeps_the_loss_of_each_room() -> None:
    project = Project(id="p", owner_id="u1", name="Obra", usage_type="RESIDENCIAL")
    rooms = [_masonry_room(0, loss_pct=10.0), _masonry_room(1, loss_pct=20.0)]
    item = build_shopping_list(project, rooms).items[0]
    memory = item.calculation
    assert memory is not None and item.stage == "ALVENARIA"

    assert [(p.room_name, p.loss_pct, p.subtotal) for p in memory.parcels] == [
        ("Quarto 0", 10.0, 894.025),
        ("Quarto 1", 20.0, 975.3),
    ]
    assert memory.parcels[0].formula == "32,51 m² × 25 un/m² × 1,1 = 894,025 un"
    term = memory.parcels[0].terms[0]
    assert (term.base_quantity, term.base_unit) == (32.51, "m²")
    assert (term.consumption, term.consumption_unit) == (25.0, "un/m²")

    assert memory.net_quantity == 1625.5  # 2 * 32.51 * 25, before loss
    assert memory.unrounded_quantity == 1869.325  # 894.025 + 975.3
    assert item.quantity == 1870
    assert memory.rounding == "1.869,325 → 1.870 un, arredondado para cima no total da obra"


def test_calculation_memory_uses_the_global_loss_when_set() -> None:
    project = Project(id="p", owner_id="u1", name="Obra", usage_type="RESIDENCIAL")
    rooms = [_masonry_room(0, loss_pct=10.0), _masonry_room(1, loss_pct=20.0)]
    for item in build_shopping_list(project, rooms, loss_override_pct=5.0).items:
        assert item.calculation is not None
        assert {p.loss_pct for p in item.calculation.parcels} == {5.0}


def _every_module_room(idx: int, loss: float) -> Room:
    return Room(
        id=f"m{idx}", project_id="p", name=f"Banheiro {idx}", surface_type="AMBIENTE",
        width_m=2.13, length_m=3.07, ceiling_height_m=2.8, openings_area_m2=1.7,
        masonry_config={"enabled": True, "mortar_mix": "1:2:8", "loss_pct": loss},
        plaster_config={
            "enabled": True, "loss_pct": loss,
            "reboco": {"enabled": True, "thickness_mm": 20.0, "mix": "1:2:8", "faces": 2},
            "contrapiso": {"enabled": True, "thickness_mm": 40.0, "mix": "1:4"},
        },
        tiling_config={
            "enabled": True, "wall_enabled": True, "wall_tile_height_m": 1.5, "loss_pct": loss,
            "adhesive_consumption_kg_m2": 6.5,
        },
        painting_config={"enabled": True, "coats": 3, "paint_yield_m2_per_l": 11.5, "loss_pct": loss},
    )


def test_every_item_has_a_memory_that_adds_up() -> None:
    project = Project(id="p", owner_id="u1", name="Obra", usage_type="RESIDENCIAL")
    items = build_shopping_list(project, [_every_module_room(1, 10.0), _every_module_room(2, 12.5)]).items
    assert len(items) == 14  # every material the engine knows, one variant of each
    for item in items:
        memory = item.calculation
        assert memory is not None, item.material
        assert [p.room_name for p in memory.parcels] == ["Banheiro 1", "Banheiro 2"]
        assert memory.unrounded_quantity == pytest.approx(sum(p.subtotal for p in memory.parcels))
        for parcel in memory.parcels:
            demand = sum(t.base_quantity * t.consumption for t in parcel.terms)
            # Nothing is rounded per room besides the areas
            assert parcel.subtotal == pytest.approx(demand * (1 + parcel.loss_pct / 100), abs=1e-4)

    formulas = {i.material: i.calculation.parcels[1].formula for i in items if i.calculation}
    assert formulas["Cimento Portland (chapisco/reboco/contrapiso)"].startswith(
        "(Chapisco: 27,42 m² × 5 mm × 420 kg/m³ + Reboco/Emboço: 54,84 m² × 20 mm × 170 kg/m³"
        " + Contrapiso: 6,54 m² × 40 mm × 340 kg/m³) × 1,125 = "
    )
    assert "3 demãos ÷ 11,5 m²/L × 1,125 = " in formulas["Tinta acrílica / látex"]
    # Tiles up to 1.5 m: the area needs more than two decimals for the formula to add up
    assert formulas[FLOOR_TILES].startswith("6,54 m² × 1,125 = ")
    assert formulas[WALL_TILES].startswith("14,6893 m² × 1,125 = ")


def test_calculation_memory_explains_closed_packages(large_project: tuple[Project, list[Room]]) -> None:
    items = {i.material: i for i in build_shopping_list(*large_project).items}
    cement = items["Cimento Portland (assentamento)"].calculation
    assert cement is not None and (cement.unrounded_quantity, cement.unit) == (950.4, "kg")
    assert cement.rounding.startswith("950,4 kg ÷ 50 kg = 19,008 → 20 sacos")
    assert cement.parcels[0].formula == "300,00 m² × 0,012 m³/m² × 240 kg/m³ × 1,1 = 950,4 kg"
    paint = items["Tinta acrílica / látex"].calculation
    assert paint is not None and "3 latas de 18 L + 2 galões de 3,6 L" in paint.rounding


def test_csv_keeps_its_six_columns(large_project: tuple[Project, list[Room]]) -> None:
    project, rooms = large_project
    shopping = build_shopping_list(project, rooms)
    content = exporter.export_shopping_list_csv(project, shopping).decode("utf-8-sig")
    rows = list(csv.reader(io.StringIO(content), delimiter=";"))
    start = rows.index(CSV_HEADER)
    table = rows[start + 1 : start + 1 + len(shopping.items)]
    assert all(len(row) == 6 for row in table)
    assert table[0] == [
        "Alvenaria", "Bloco cerâmico 9x19x19 cm", "Assentamento com margem de quebra", "8250", "un", "",
    ]
    assert rows[start + 1 + len(table)] == []


def test_whatsapp_text_has_packages_and_essential_specs() -> None:
    project = Project(id="p", owner_id="u1", name="Casa *Nova*", usage_type="RESIDENCIAL")
    room = Room(
        id="r", project_id="p", name="Sala", surface_type="AMBIENTE",
        width_m=4.0, length_m=5.0, ceiling_height_m=2.7, openings_area_m2=3.6,
        masonry_config={"enabled": True, "loss_pct": 10.0},
        tiling_config={"enabled": True, "loss_pct": 10.0, "adhesive_consumption_kg_m2": 0.9},
        painting_config={"enabled": True, "coats": 3, "loss_pct": 5.0},
    )
    text = build_shopping_list(project, [room]).whatsapp_text
    assert text is not None and text.split("\n") == [
        "*Lista de materiais*",
        "Obra: *Casa Nova*",
        "",
        "*Alvenaria*",
        "- Bloco cerâmico 9x19x19 cm: 1.238 un",
        "- Cimento Portland (assentamento): 3 sacos de 50 kg",
        "- Areia média lavada (assentamento): 0,69 m³",
        "",
        "*Pisos e Azulejos*",
        "- Revestimento de piso (cerâmica / porcelanato), paginação reta, caixa de 2,00 m²: 11 caixas",
        "- Argamassa colante AC-II: 1 saco de 20 kg",
        "- Rejunte cimentício / acrílico: 2 sacos de 5 kg + 1 de 1 kg (total: 11 kg)",
        "",
        "*Pintura*",
        "- Selador / Fundo preparador: 2 galões de 3,6 L (consumo: 6,8 L)",
        "- Massa corrida PVA: 3 barricas de 25 kg",
        "- Tinta acrílica / látex: 1 lata de 18 L + 1 galão de 3,6 L (consumo: 20,5 L)",
        "",
        "Quantidades já com a margem de perda.",
    ]


def test_whatsapp_text_is_empty_without_items() -> None:
    project = Project(id="p", owner_id="u1", name="Obra", usage_type="RESIDENCIAL")
    bare = Room(
        id="r", project_id="p", name="Sala", surface_type="AMBIENTE",
        width_m=4.0, length_m=5.0, ceiling_height_m=2.7, openings_area_m2=0.0,
    )
    for rooms in ([], [bare]):
        shopping = build_shopping_list(project, rooms)
        assert shopping.items == []
        assert shopping.whatsapp_text is None


# --- Floor and wall tiles, reserve, grout packs and cement note ---------------------------


def _obra() -> Project:
    return Project(id="p", owner_id="u1", name="Obra", usage_type="REFORMA")


def _bathroom(idx: int = 1, **tiling) -> Room:
    """5.00 m² of floor and 22.80 m² of walls: 5.5 m² and 25.08 m² with the loss."""
    return Room(
        id=f"b{idx}", project_id="p", name=f"Banheiro {idx}", surface_type="AMBIENTE",
        width_m=2.0, length_m=2.5, ceiling_height_m=2.7, openings_area_m2=1.5,
        tiling_config={"enabled": True, "wall_enabled": True, "loss_pct": 10.0, **tiling},
    )


def test_floor_and_wall_tiles_are_bought_apart() -> None:
    room = _bathroom(box_area_m2=2.0, wall_box_area_m2=1.5, floor_reserve_boxes=1, wall_reserve_boxes=2)
    items = {i.material: i for i in build_shopping_list(_obra(), [room]).items}

    floor, wall = items[FLOOR_TILES], items[WALL_TILES]
    assert floor.quantity == 3 + 1  # 5.5 / 2.0
    assert wall.quantity == 17 + 2  # 25.08 / 1.5
    assert floor.specification == (
        "Paginação reta • caixa de 2,00 m² • inclui 1 caixa de reserva (5,50 m² c/ perda)"
    )
    assert wall.specification == (
        "Paginação reta • caixa de 1,50 m² • inclui 2 caixas de reserva (25,08 m² c/ perda)"
    )
    # Adhesive and grout still cover both areas: 30.58 m² * 5 kg and * 0.5 kg
    assert items["Argamassa colante AC-II"].quantity == 8
    assert items["Rejunte cimentício / acrílico"].quantity == 16


@pytest.mark.parametrize("box_area", [None, 1.44])
def test_rooms_saved_before_the_split_inherit_the_box_and_have_no_reserve(box_area: float | None) -> None:
    legacy = _bathroom(**({} if box_area is None else {"box_area_m2": box_area}))
    assert not {"wall_box_area_m2", "floor_reserve_boxes", "wall_reserve_boxes"} & set(legacy.tiling_config)
    size = box_area or 2.0
    items = {i.material: i for i in build_shopping_list(_obra(), [legacy]).items}
    assert items[FLOOR_TILES].quantity == math.ceil(5.5 / size)
    assert items[WALL_TILES].quantity == math.ceil(25.08 / size)
    for material in (FLOOR_TILES, WALL_TILES):
        assert "reserva" not in items[material].specification
        assert items[material].calculation is not None and items[material].calculation.reserve is None


def test_reserve_is_apart_from_the_loss_and_added_after_rounding() -> None:
    rooms = [_bathroom(1, floor_reserve_boxes=1), _bathroom(2, floor_reserve_boxes=2)]
    floor = next(i for i in build_shopping_list(_obra(), rooms).items if i.material == FLOOR_TILES)
    memory = floor.calculation
    assert memory is not None
    assert floor.quantity == 9  # 11 m² / 2 m² = 5.5 -> 6, plus 3
    assert memory.unrounded_quantity == 11.0  # the reserve is not part of the demand
    assert [(p.subtotal, p.loss_pct, p.reserve_boxes) for p in memory.parcels] == [(5.5, 10.0, 1), (5.5, 10.0, 2)]
    assert memory.rounding.startswith("11 m² ÷ 2 m² = 5,5 → 6 caixas")
    assert memory.reserve == "6 caixas pelo cálculo, já com a perda + 3 de reserva técnica = 9 caixas"


def test_reserve_is_ignored_where_nothing_is_tiled() -> None:
    room = _bathroom(wall_enabled=False, wall_reserve_boxes=5)
    materials = [i.material for i in build_shopping_list(_obra(), [room]).items]
    assert FLOOR_TILES in materials and WALL_TILES not in materials


def test_grout_packs_reach_every_output() -> None:
    project = _obra()
    shopping = build_shopping_list(project, [_bathroom()])
    grout = next(i for i in shopping.items if i.material.startswith("Rejunte"))
    assert (grout.quantity, grout.unit) == (16, "kg")  # 15.29 kg
    assert grout.packaging_note == "3 sacos de 5 kg + 1 de 1 kg"
    assert grout.calculation is not None and grout.packaging_note in grout.calculation.rounding
    assert f"{grout.packaging_note} (total: 16 kg)" in (shopping.whatsapp_text or "")
    rows = list(csv.reader(io.StringIO(
        exporter.export_shopping_list_csv(project, shopping).decode("utf-8-sig")), delimiter=";"))
    row = next(r for r in rows if len(r) > 1 and r[1] == grout.material)
    assert row == ["Pisos e Azulejos", grout.material, grout.specification, "16", "kg", grout.packaging_note]


def test_demands_are_added_up_before_any_rounding() -> None:
    # 1.01 m² of plaster, 5 mm, 1:3: 2.3331 kg and 0.00583275 m³ in each of the 150 rooms
    rooms = [
        Room(
            id=f"r{i}", project_id="p", name=f"R{i}", surface_type="MURO",
            width_m=0.1, length_m=1.01, ceiling_height_m=1.0, openings_area_m2=0.0,
            plaster_config={"enabled": True, "loss_pct": 10.0, "reboco": {"enabled": False}},
            painting_config={"enabled": True, "coats": 1, "paint_yield_m2_per_l": 7.0, "loss_pct": 0.0},
        )
        for i in range(150)
    ]
    items = {i.material: i for i in build_shopping_list(_obra(), rooms).items}
    cement = items["Cimento Portland (chapisco/reboco/contrapiso)"].calculation
    sand = items["Areia lavada (revestimento de base)"]
    paint = items["Tinta acrílica / látex"].calculation
    assert cement is not None and sand.calculation is not None and paint is not None
    assert cement.unrounded_quantity == pytest.approx(349.965, abs=1e-4)  # 2.33 * 150 would be 349.5
    assert sand.calculation.unrounded_quantity == pytest.approx(0.8749125, abs=1e-3)  # not 0.006 * 150
    assert paint.unrounded_quantity == pytest.approx(21.642857, abs=1e-3)  # 0.14 * 150 would be 21
    assert sand.quantity == 0.88  # up, in two decimals
    assert "→ 0,88 m³, arredondado para cima em 2 casas" in sand.calculation.rounding


def test_api_keeps_the_decimals_of_each_room() -> None:
    calc = calculate_room(
        width_m=3.01, length_m=3.07, ceiling_height_m=2.7, masonry_config={"enabled": True},
        plaster_config={"enabled": True}, tiling_config={"enabled": True}, painting_config={"enabled": True},
    )
    assert calc.masonry is not None and calc.masonry.cement_kg != round(calc.masonry.cement_kg, 2)
    shown = calc.model_dump(mode="json")
    for module, field, decimals in [
        ("masonry", "cement_kg", 2), ("masonry", "sand_m3", 3), ("masonry", "mortar_volume_m3", 4),
        ("plaster", "cement_kg", 2), ("plaster", "sand_m3", 3), ("tiling", "area_with_loss_m2", 2),
        ("tiling", "grout_kg", 2), ("painting", "paint_liters", 2), ("painting", "putty_kg", 2),
    ]:
        assert shown[module][field] == round(getattr(getattr(calc, module), field), decimals), (module, field)


def _cement_room(length_m: float, *, plaster: bool = True) -> Room:
    return Room(
        id="c", project_id="p", name="Muro", surface_type="MURO",
        width_m=0.1, length_m=length_m, ceiling_height_m=1.0, openings_area_m2=0.0,
        masonry_config={"enabled": True, "loss_pct": 0.0},
        plaster_config={"enabled": plaster, "loss_pct": 0.0, "chapisco": {"enabled": False}},
    )


def test_cement_note_shows_the_saving_without_changing_the_stages() -> None:
    project = _obra()
    # 10 m²: 28.8 kg of laying mortar and 48 kg of plaster -> 1 + 1 bags, and 76.8 kg still need 2
    same = build_shopping_list(project, [_cement_room(10.0)])
    assert same.cement_note == (
        "Cimento da obra inteira (alvenaria + revestimento de base): 2 sacos de 50 kg,"
        " comprando por etapa ou de uma só vez."
    )
    # 25 m²: 72 kg + 120 kg -> 2 + 3 bags, but 192 kg fit in 4
    shopping = build_shopping_list(project, [_cement_room(25.0)])
    assert [i.quantity for i in shopping.items if i.material.startswith("Cimento")] == [2, 3]
    assert shopping.cement_note == (
        "Cimento da obra inteira (alvenaria + revestimento de base): 4 sacos de 50 kg"
        " se a compra for feita de uma só vez, 1 a menos que a soma das etapas (5)."
    )
    assert shopping.cement_note in (shopping.whatsapp_text or "")
    assert "obra inteira" not in exporter.export_shopping_list_csv(project, shopping).decode("utf-8-sig")
    # A single stage has nothing to combine
    single = build_shopping_list(project, [_cement_room(25.0, plaster=False)])
    assert single.cement_note is None and "obra inteira" not in (single.whatsapp_text or "")


def test_cement_note_is_in_the_pdf(monkeypatch: pytest.MonkeyPatch) -> None:
    texts: list[str] = []
    real = exporter.Paragraph
    monkeypatch.setattr(exporter, "Paragraph", lambda text, *a, **k: texts.append(text) or real(text, *a, **k))
    shopping = build_shopping_list(_obra(), [_cement_room(25.0), _bathroom(wall_reserve_boxes=2)])
    assert exporter.export_shopping_list_pdf(_obra(), [], shopping).startswith(b"%PDF-")
    assert shopping.cement_note in texts
    assert any("inclui 2 caixas de reserva" in t for t in texts)
    assert any("<b>3 sacos de 5 kg + 1 de 1 kg</b>" in t for t in texts)


def test_csv_has_six_columns_with_the_new_lines() -> None:
    project = _obra()
    room = _bathroom(wall_box_area_m2=1.5, floor_reserve_boxes=1)
    shopping = build_shopping_list(project, [_cement_room(25.0), room])
    rows = list(csv.reader(io.StringIO(
        exporter.export_shopping_list_csv(project, shopping).decode("utf-8-sig")), delimiter=";"))
    start = rows.index(CSV_HEADER) + 1
    table = rows[start : start + len(shopping.items)]
    assert [r[1] for r in table] == [i.material for i in shopping.items]
    assert {len(r) for r in table} == {6}
    assert rows[start + len(table)] == []
