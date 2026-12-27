"""Waterproofing systems, kept in `rooms.extras_config`: areas, packages, cement, outputs and purchases."""

import csv
import io
from typing import Any

from fastapi.testclient import TestClient
import pytest

from app.models.project import Project
from app.models.room import Room
from app.schemas.calculation import ShoppingListItem, ShoppingListResponse, WaterproofingResult
from app.services.aggregator import build_shopping_list
from app.services.calculator import calculate_room

PROJECT = Project(id="p", owner_id="u", name="Casa", usage_type="REFORMA")
# Floor 12 m², perimeter 14 m; without the doors, 12,40 m × 0,30 m = 3,72 m² of upturn
SIZE = {"width_m": 3.0, "length_m": 4.0, "ceiling_height_m": 2.7}
DOORS = {"kind": "porta", "width_m": 0.8, "height_m": 2.1, "quantity": 2}
MODULES = {
    "masonry_config": {"enabled": True},
    "plaster_config": {"enabled": True, "contrapiso": {"enabled": True}},
    "tiling_config": {"enabled": True, "wall_enabled": True},
    "painting_config": {"enabled": True},
}
KEY = "impermeabilizacao:"
POLYMER, SHEET, ACRYLIC = f"{KEY}polymer-mortar:18.0", f"{KEY}asphalt-sheet:10.0", f"{KEY}acrylic-membrane:18.0"
MESH = f"{KEY}reinforcement-mesh:50.0"
PRIMER, CEMENT, SAND = f"{KEY}asphalt-primer", f"{KEY}protection-cement", f"{KEY}protection-sand"
FULL_SHEET = {"system": "MANTA_ASFALTICA", "protection": {"enabled": True}}


def _extras(*openings: dict[str, Any], **config: Any) -> dict[str, Any]:
    return {"openings": list(openings), "waterproofing": {"enabled": True, **config}}


def _list(*extras: Any, loss: float | None = None, **modules: Any) -> ShoppingListResponse:
    rooms = [
        Room(
            id=str(i), project_id="p", name=f"Sala {i}", surface_type="AMBIENTE", openings_area_m2=0.0,
            **SIZE, extras_config=e, **modules,
        )
        for i, e in enumerate(extras)
    ]
    return build_shopping_list(PROJECT, rooms, loss)


def _items(*extras: Any, loss: float | None = None, **modules: Any) -> dict[str | None, ShoppingListItem]:
    return {i.item_key: i for i in _list(*extras, loss=loss, **modules).items if i.stage == "IMPERMEABILIZACAO"}


def _result(*openings: dict[str, Any], loss: float | None = None, **config: Any) -> WaterproofingResult:
    extras = _extras(*openings, **config)
    result = calculate_room(**SIZE, extras_config=extras, loss_override_pct=loss).waterproofing
    assert result
    return result


def _formula(item: ShoppingListItem) -> str:
    assert item.calculation
    return item.calculation.parcels[0].formula


# --- Off by default -----------------------------------------------------------------------


@pytest.mark.parametrize("config", [None, {}, {"enabled": False, "system": "MANTA_ASFALTICA"}])
def test_absent_or_off_changes_nothing_and_shows_no_stage(config: Any) -> None:
    before, after = _list(None, **MODULES), _list({"waterproofing": config}, **MODULES)
    assert after == before
    assert "IMPERMEABILIZACAO" not in [s.stage for s in after.stages]
    assert "Impermeabilização" not in str(after)


def test_the_other_modules_keep_their_figures() -> None:
    before, after = _list(None, **MODULES), _list(_extras(**FULL_SHEET), **MODULES)
    assert [i for i in after.items if i.stage != "IMPERMEABILIZACAO"] == before.items


def test_a_linear_wall_has_no_waterproofing() -> None:
    wall = calculate_room(0.14, 10.0, 2.0, surface_type="MURO", extras_config=_extras(extra_area_m2=5))
    assert wall.waterproofing is None


# --- Areas --------------------------------------------------------------------------------


def test_the_upturn_skips_the_doors_like_the_baseboard() -> None:
    listed, manual, none = _result(DOORS, doors_width_m=5), _result(doors_width_m=0.9), _result()
    assert [(r.doors_source, r.doors_width_m, r.upturn_area_m2, r.area_m2) for r in (listed, manual, none)] == [
        ("LISTA", 1.6, 3.72, 15.72), ("MANUAL", 0.9, 3.93, 15.93), ("NENHUM", 0.0, 4.2, 16.2),
    ]
    assert _result(doors_width_m=50).upturn_area_m2 == 0


def test_the_upturn_is_optional_and_the_extra_area_adds_up() -> None:
    result = _result(DOORS, upturn_enabled=False, extra_area_m2=2.5)
    assert (result.upturn_height_m, result.upturn_area_m2, result.area_m2) == (0, 0, 14.5)


# --- Systems ------------------------------------------------------------------------------


def test_polymer_mortar_in_closed_boxes() -> None:
    [item] = _items(_extras(DOORS)).values()
    assert (item.item_key, item.material) == (POLYMER, "Argamassa polimérica flexível")
    assert (item.quantity, item.unit) == (3.0, "caixas 18 kg")
    assert item.specification == "Caixa de 18 kg (consumo estimado: 51,9 kg)"
    assert _formula(item) == (
        "(Piso: 12,00 m² × 3 kg/m² + Subida nas paredes: (14,00 m − 1,60 m de portas) × 0,30 m × 3 kg/m²)"
        " × 1,1 = 51,876 kg"
    )
    assert item.calculation and item.calculation.rounding == (
        "51,876 kg ÷ 18 kg = 2,882 → 3 caixas, arredondado para cima no total da obra"
    )


def test_acrylic_membrane_has_its_own_consumption_and_pail() -> None:
    [item] = _items(_extras(DOORS, system="MEMBRANA_ACRILICA")).values()
    assert (item.item_key, item.quantity, item.unit) == (ACRYLIC, 2.0, "baldes 18 kg")  # 22,48 kg
    small = {"system": "MEMBRANA_ACRILICA", "acrylic": {"package_kg": 3.6}}
    [item] = _items(_extras(DOORS, **small)).values()
    assert (item.item_key, item.quantity, item.unit) == (f"{KEY}acrylic-membrane:3.6", 7.0, "baldes 3,6 kg")


def test_asphalt_sheet_with_overlap_and_primer() -> None:
    items = _items(_extras(DOORS, system="MANTA_ASFALTICA"))
    assert list(items) == [SHEET, PRIMER]
    sheet, primer = items[SHEET], items[PRIMER]
    assert (sheet.quantity, sheet.unit) == (2.0, "rolos 10 m²")
    assert sheet.specification == "Rolo de 10 m² (área estimada: 17,3 m²)"
    assert _formula(sheet) == (
        "(Piso: 12,00 m² × 1,1 de sobreposição + Subida nas paredes: (14,00 m − 1,60 m de portas) × 0,30 m"
        " × 1,1 de sobreposição) × 1 = 17,292 m²"
    )
    # The primer covers the area once: the overlap does not count
    assert (primer.quantity, primer.unit, primer.packaging_note, primer.package_quantity) == (
        5.5, "L", "2 galões de 3,6 L", 7.2,
    )
    assert _formula(primer).endswith("× 0,35 L/m²) × 1 = 5,502 L")

    bare = _items(_extras(system="MANTA_ASFALTICA", upturn_enabled=False, sheet={"primer": False, "overlap_pct": 0}))
    assert list(bare) == [SHEET]
    assert _formula(bare[SHEET]) == "12,00 m² × 1 = 12 m²"


@pytest.mark.parametrize(("roll", "extra", "rolls"), [(10, 0, 2), (11, 0, 2), (13.2, 0, 1), (10, 8, 3), (10, 6.2, 3)])
def test_rolls_round_up_without_float_noise(roll: float, extra: float, rolls: int) -> None:
    result = _result(system="MANTA_ASFALTICA", upturn_enabled=False, extra_area_m2=extra, sheet={"roll_area_m2": roll})
    assert result.packages_count == rolls  # 13,2 ÷ 13,2 is exactly one


def test_packages_round_once_for_the_whole_project() -> None:
    config = _extras(upturn_enabled=False, polymer={"loss_pct": 0, "package_kg": 24})
    [item] = _items(config, config).values()
    assert item.quantity == 3  # 72 ÷ 24; room by room, 1,5 boxes would become 2 + 2


def test_the_global_loss_replaces_the_losses_but_not_the_overlap() -> None:
    config = {**FULL_SHEET, "sheet": {"loss_pct": 5}, "upturn_enabled": False}
    own, none = _result(**config), _result(**config, loss=0)
    assert (own.demand, none.demand) == (13.86, 13.2)
    assert own.protection and none.protection
    assert (own.protection.loss_pct, none.protection.loss_pct) == (10, 0)
    assert _result(upturn_enabled=False, loss=20).demand == 43.2


# --- Mechanical protection and cement -----------------------------------------------------


def test_protection_covers_only_the_floor() -> None:
    items = _items(_extras(DOORS, **FULL_SHEET))
    assert _formula(items[CEMENT]) == "12,00 m² × 30 mm × 420 kg/m³ × 1,1 = 166,32 kg"
    assert (items[CEMENT].quantity, items[CEMENT].unit) == (4.0, "sacos 50 kg")
    assert _formula(items[SAND]) == "12,00 m² × 30 mm × 1,05 m³/m³ × 1,1 = 0,4158 m³"
    assert (items[SAND].quantity, items[SAND].unit) == (0.42, "m³")


def test_the_cement_note_names_only_the_stages_that_use_it() -> None:
    protected = _extras(**FULL_SHEET)
    everything = _list(protected, **MODULES)
    note = everything.cement_note or ""
    assert note.startswith(
        "Cimento da obra inteira (alvenaria + revestimento de base + impermeabilização): 13 sacos de 50 kg"
    )
    assert note in (everything.whatsapp_text or "")
    hints = {s.stage: s.cement_hint for s in everything.stages if s.cement_hint}
    assert list(hints) == ["ALVENARIA", "REVESTIMENTO_BASE", "IMPERMEABILIZACAO"]
    assert "Revestimento de Base (" in hints["ALVENARIA"] and " e Impermeabilização (4 sacos" in hints["ALVENARIA"]

    pair = _list(protected, masonry_config={"enabled": True}).cement_note or ""
    assert pair.startswith("Cimento da obra inteira (alvenaria + impermeabilização): ")
    assert _list(protected).cement_note is None  # a single stage
    without = _list(_extras(), **MODULES).cement_note or ""
    assert without.startswith("Cimento da obra inteira (alvenaria + revestimento de base): ")


def test_protection_never_mixes_with_the_contrapiso() -> None:
    before = {i.item_key: i for i in _list(None, **MODULES).items}
    after = {i.item_key: i for i in _list(_extras(**FULL_SHEET), **MODULES).items}
    key = "revestimento-base:plaster-cement"
    assert after[key] == before[key] and CEMENT in after


# --- API, outputs and purchases -----------------------------------------------------------


@pytest.fixture
def url(client: TestClient, admin_headers: dict[str, str]) -> str:
    created = client.post("/api/projects", headers=admin_headers, json={"name": "Casa", "usage_type": "REFORMA"})
    return f"/api/projects/{created.json()['id']}"


def _add(client: TestClient, headers: dict[str, str], url: str, extras: Any, code: int = 201) -> Any:
    resp = client.post(f"{url}/rooms", headers=headers, json={"name": "Área", **SIZE, "extras_config": extras})
    assert resp.status_code == code, resp.text
    return resp.json()


@pytest.mark.parametrize(
    "config",
    [
        {"system": "OUTRO"}, {"upturn_height_m": 0}, {"upturn_height_m": 2.1}, {"doors_width_m": -1},
        {"extra_area_m2": -1}, {"extra_area_m2": 501}, {"polymer": {"consumption_kg_m2": 0}},
        {"polymer": {"consumption_kg_m2": 20.1}}, {"polymer": {"package_kg": 0}}, {"acrylic": {"package_kg": 51}},
        {"acrylic": {"consumption_kg_m2": -1}}, {"polymer": {"loss_pct": 51}}, {"sheet": {"roll_area_m2": 0}},
        {"sheet": {"overlap_pct": -1}}, {"sheet": {"overlap_pct": 51}}, {"sheet": {"primer_l_m2": 0}},
        {"protection": {"thickness_mm": 0}}, {"protection": {"thickness_mm": 151}}, {"protection": {"mix": "1:6"}},
    ],
)
def test_api_refuses_invalid_values(
    client: TestClient, admin_headers: dict[str, str], url: str, config: dict[str, Any]
) -> None:
    _add(client, admin_headers, url, _extras(**config), 422)


def test_mesh_is_off_by_default() -> None:
    assert _result(DOORS).reinforcement is None
    assert MESH not in _items(_extras(DOORS))
    # The figures of the mesh do nothing while it is off
    assert _list(_extras(DOORS, reinforcement_extra_m2=9)) == _list(_extras(DOORS))


@pytest.mark.parametrize("system", ["ARGAMASSA_POLIMERICA", "MANTA_ASFALTICA", "MEMBRANA_ACRILICA"])
def test_mesh_adds_one_item_and_changes_no_other(system: str) -> None:
    before = _items(_extras(DOORS, system=system))
    after = _items(_extras(DOORS, system=system, reinforcement_enabled=True, reinforcement_extra_m2=0.5))
    mesh = after.pop(MESH)
    assert after == before
    assert (mesh.material, mesh.quantity) == ("Tela de reforço (poliéster/véu)", 1)
    assert (mesh.unit, mesh.specification) == ("rolos 50 m²", "Rolo de 50 m² (área estimada: 3,3 m²)")
    assert mesh.calculation and mesh.calculation.unrounded_quantity == 3.278  # (12,4 × 0,2 + 0,5) × 1,1
    assert "(14,00 m − 1,60 m de portas) × 0,20 m" in _formula(mesh)


def test_mesh_width_roll_and_global_loss() -> None:
    config = {"reinforcement_enabled": True, "reinforcement_width_m": 0.5, "reinforcement_roll_m2": 5}
    result = _result(DOORS, **config).reinforcement
    assert result and (result.strip_area_m2, result.demand_m2, result.rolls_count) == (6.2, 6.82, 2)
    # Without the upturn the strip is still there
    flat = _result(DOORS, upturn_enabled=False, **config).reinforcement
    assert flat == result
    override = _result(DOORS, loss=0, **config).reinforcement
    assert override and (override.loss_pct, override.demand_m2) == (0, 6.2)
    # The rolls are rounded once for the project
    rooms = [_extras(DOORS, **config)] * 2
    assert _items(*rooms)[f"{KEY}reinforcement-mesh:5.0"].quantity == 3


@pytest.mark.parametrize(
    "config",
    [
        {"reinforcement_width_m": 0.04}, {"reinforcement_width_m": 2.1}, {"reinforcement_extra_m2": -1},
        {"reinforcement_extra_m2": 501}, {"reinforcement_roll_m2": 0}, {"reinforcement_loss_pct": 51},
    ],
)
def test_mesh_refuses_invalid_values(
    client: TestClient, admin_headers: dict[str, str], url: str, config: dict[str, Any]
) -> None:
    _add(client, admin_headers, url, _extras(reinforcement_enabled=True, **config), 422)


def test_mesh_in_every_output(client: TestClient, admin_headers: dict[str, str], url: str) -> None:
    _add(client, admin_headers, url, _extras(DOORS, reinforcement_enabled=True))
    listed = client.get(f"{url}/shopping-list?stage=IMPERMEABILIZACAO", headers=admin_headers).json()
    assert "- Tela de reforço (poliéster/véu): 1 rolo de 50 m²\n" in listed["whatsapp_text"]
    export = client.get(f"{url}/export/csv", headers=admin_headers).content.decode("utf-8-sig")
    [row] = [r for r in csv.reader(io.StringIO(export), delimiter=";") if "Tela de reforço (poliéster/véu)" in r]
    assert len(row) == 6
    assert client.get(f"{url}/export/pdf", headers=admin_headers).content.startswith(b"%PDF-")


def test_every_output(client: TestClient, admin_headers: dict[str, str], url: str) -> None:
    def get(path: str) -> Any:
        resp = client.get(url + path, headers=admin_headers)
        assert resp.status_code == 200
        return resp

    _add(client, admin_headers, url, _extras(DOORS, **FULL_SHEET))
    _add(client, admin_headers, url, _extras(DOORS, polymer={"package_kg": 50}, upturn_enabled=False))
    text = get("/shopping-list?stage=IMPERMEABILIZACAO").json()["whatsapp_text"]
    assert (
        "Etapa: *Impermeabilização*\n\n"
        "- Argamassa polimérica flexível: 1 caixa de 50 kg\n"
        "- Manta asfáltica: 2 rolos de 10 m²\n"
        "- Primer asfáltico: 2 galões de 3,6 L (consumo: 5,5 L)\n"
        "- Cimento Portland (proteção mecânica): 4 sacos de 50 kg\n"
        "- Areia média lavada (proteção mecânica): 0,42 m³\n"
    ) in text
    for query in ("", "?stage=IMPERMEABILIZACAO"):
        rows = list(csv.reader(io.StringIO(get(f"/export/csv{query}").content.decode("utf-8-sig")), delimiter=";"))
        table = [row for row in rows if row and row[0] == "Impermeabilização"]
        assert len(table) == 5 and {len(row) for row in table} == {6}
        assert get(f"/export/pdf{query}").content.startswith(b"%PDF-")


@pytest.mark.parametrize(
    "config",
    [
        {}, {"system": "MEMBRANA_ACRILICA"}, {"system": "MEMBRANA_ACRILICA", "acrylic": {"package_kg": 3.6}},
        FULL_SHEET, {**FULL_SHEET, "extra_area_m2": 60},  # the primer goes from gallons to cans
    ],
)
def test_buying_what_is_suggested_closes_every_item(
    client: TestClient, admin_headers: dict[str, str], url: str, config: dict[str, Any]
) -> None:
    room = _add(client, admin_headers, url, _extras(DOORS, **config))
    shopping = client.get(f"{url}/shopping-list", headers=admin_headers).json()
    client.post(f"{url}/purchases/start", headers=admin_headers)
    for item in shopping["items"]:
        body = {"item_key": item["item_key"], "quantity": str(item["package_quantity"] or item["quantity"])}
        resp = client.post(f"{url}/purchases/entries", headers=admin_headers, json=body)
        assert resp.status_code == 201
    summary = resp.json()
    assert {i["status"] for i in summary["items"]} == {"COMPRADO"}
    assert {i["excess"] for i in summary["items"]} == {"0"}
    assert summary["diverged"] is False and [s["stage"] for s in summary["stages"]] == ["IMPERMEABILIZACAO"]

    # The copy takes the settings and leaves the purchases
    copy = client.post(f"{url}/duplicate", headers=admin_headers).json()
    assert copy["rooms"][0]["extras_config"] == room["extras_config"]
    bought = client.get(f"/api/projects/{copy['id']}/purchases", headers=admin_headers).json()
    assert bought["started_at"] is None and bought["items"] == []

    # With the module off, what was bought stays in its stage, out of the budget
    client.put(f"{url}/rooms/{room['id']}", headers=admin_headers, json={"extras_config": None})
    after = client.post(f"{url}/purchases/refresh", headers=admin_headers).json()
    assert {(i["stage"], i["in_budget"], i["status"]) for i in after["items"]} == {
        ("IMPERMEABILIZACAO", False, "EXCESSO")
    }


def test_keys_ignore_consumption_and_loss_but_not_the_product() -> None:
    same = _items(
        _extras(), _extras(polymer={"consumption_kg_m2": 4, "loss_pct": 0}), _extras(polymer={"package_kg": 20}),
        _extras(system="MANTA_ASFALTICA"), _extras(system="MANTA_ASFALTICA", sheet={"roll_area_m2": 15}),
    )
    assert set(same) == {
        POLYMER, f"{KEY}polymer-mortar:20.0", SHEET, f"{KEY}asphalt-sheet:15.0", PRIMER,
    }
