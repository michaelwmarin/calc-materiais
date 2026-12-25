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
from app.services.templates import PROJECT_TEMPLATES, list_templates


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
        in items["Revestimento cerâmico / porcelanato"].specification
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
            loss_pct=10.0, net_area_m2=10.0, net_area_exact_m2=10.0, laying_pattern="RETO", box_area_m2=2.0, boxes_count=11,
            area_with_loss_m2=noise(22.0), adhesive_type="AC-I",
            adhesive_kg=noise(100.0), grout_kg=noise(7.0),
        ),
        painting=SimpleNamespace(
            loss_pct=0.0, coats=2, paintable_area_m2=10.0, sealer_liters=0.0, paint_liters=0.0,
            putty_type="MASSA_CORRIDA", putty_kg=noise(75.0),
        ),
    )
    monkeypatch.setattr(aggregator, "calculate_room", lambda **_: calc)
    room = Room(id="r", project_id="p", name="R", surface_type="AMBIENTE")
    project = Project(id="p", owner_id="u1", name="Obra", usage_type="RESIDENCIAL")
    return {i.material: i.quantity for i in build_shopping_list(project, [room]).items}


PACKAGED_MATERIALS = {
    "Bloco": 50,
    "Cimento Portland (assentamento)": 3,
    "Cal hidratada (assentamento)": 3,
    "Cimento Portland (chapisco/reboco/contrapiso)": 4,
    "Cal hidratada (reboco/emboço)": 4,
    "Revestimento cerâmico / porcelanato": 11,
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
    assert items["Revestimento cerâmico / porcelanato"] == 3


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
    assert len(items) == 13  # every material the engine knows, one variant of each
    for item in items:
        memory = item.calculation
        assert memory is not None, item.material
        assert [p.room_name for p in memory.parcels] == ["Banheiro 1", "Banheiro 2"]
        assert memory.unrounded_quantity == pytest.approx(sum(p.subtotal for p in memory.parcels))
        for parcel in memory.parcels:
            demand = sum(t.base_quantity * t.consumption for t in parcel.terms)
            # The engine rounds each room to cents of kg/L (each layer, in plaster)
            assert parcel.subtotal == pytest.approx(demand * (1 + parcel.loss_pct / 100), abs=0.021)

    formulas = {i.material: i.calculation.parcels[1].formula for i in items if i.calculation}
    assert formulas["Cimento Portland (chapisco/reboco/contrapiso)"].startswith(
        "(Chapisco: 27,42 m² × 5 mm × 420 kg/m³ + Reboco/Emboço: 54,84 m² × 20 mm × 170 kg/m³"
        " + Contrapiso: 6,54 m² × 40 mm × 340 kg/m³) × 1,125 = "
    )
    assert "3 demãos ÷ 11,5 m²/L × 1,125 = " in formulas["Tinta acrílica / látex"]
    # Tiles up to 1.5 m: the area needs more than two decimals for the formula to add up
    assert formulas["Revestimento cerâmico / porcelanato"].startswith("21,2293 m² × 1,125 = ")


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
        "- Areia média lavada (assentamento): 0,68 m³",
        "",
        "*Pisos e Azulejos*",
        "- Revestimento cerâmico / porcelanato, paginação reta, caixa de 2,00 m²: 11 caixas",
        "- Argamassa colante AC-II: 1 saco de 20 kg",
        "- Rejunte cimentício / acrílico, embalagem de 1 kg ou 5 kg: 11 kg",
        "",
        "*Pintura*",
        "- Selador / Fundo preparador: 2 galões de 3,6 L (total: 6,8 L)",
        "- Massa corrida PVA: 3 barricas de 25 kg",
        "- Tinta acrílica / látex: 1 lata de 18 L + 1 galão de 3,6 L (total: 20,5 L)",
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
