"""Roof in the table of elements: geometry, coverings, woodwork, API next to the concrete, outputs and purchases."""

import csv
import io
from typing import Any

from fastapi.testclient import TestClient
from pydantic import ValidationError
import pytest
from sqlalchemy.orm import Session

from app.core.audit_store import audit_store
from app.core.security import hash_password
from app.models.audit_event import AuditEvent
from app.models.element import ProjectElement
from app.models.project import Project
from app.models.purchase import PurchaseItem
from app.models.room import Room
from app.models.user import User
from app.schemas.calculation import ShoppingListItem, ShoppingListResponse
from app.schemas.roof import RoofConfig, RoofResult
from app.services.aggregator import build_shopping_list
from app.services.concrete import STRUCTURAL_NOTE
from app.services.roof import ROOF_NOTE, calculate_roof, roof_demands
from app.services.rooms import room_from_template
from app.services.templates import PROJECT_TEMPLATES

# 10 × 6 m with eaves of 0,50 m: 11 × 7 = 77 m² of projection
CERAMIC = {
    "system": "CERAMICA", "ridge_enabled": True, "battens_enabled": True, "rafters_enabled": True,
    "purlins_enabled": True, "gutter_enabled": True, "gutter_length_m": 22.0,
}
SHEETS = {"system": "FIBROCIMENTO", "waters": 1, "fixers_enabled": True}
METAL = {
    "system": "METALICA", "waters": 4, "ridge_enabled": True, "fixers_enabled": True, "gutter_enabled": True,
    "gutter_length_m": 36.0, "flashing_enabled": True, "flashing_length_m": 7.0, "trim_loss_pct": 0.0,
}
CONCRETE = {"shape": "VOLUME", "volume_m3": 1.0}


def _project(*configs: dict[str, Any]) -> Project:
    project = Project(id="p", owner_id="u", name="Casa", usage_type="REFORMA")
    for i, config in enumerate(configs):
        kind = "TELHADO" if "system" in config else "CONCRETO"
        project.elements.append(ProjectElement(id=str(i), element_type=kind, name=f"Peça {i}", config=config))
    return project


def _list(*configs: dict[str, Any], loss: float | None = None) -> ShoppingListResponse:
    return build_shopping_list(_project(*configs), [], loss)


def _items(*configs: dict[str, Any], loss: float | None = None) -> dict[str, ShoppingListItem]:
    return {str(i.item_key).removeprefix("telhado:"): i for i in _list(*configs, loss=loss).items}


def _bought(*configs: dict[str, Any], loss: float | None = None) -> dict[str, tuple[float, str]]:
    return {key: (i.quantity, i.unit) for key, i in _items(*configs, loss=loss).items()}


def _result(**config: Any) -> RoofResult:
    return calculate_roof(RoofConfig(**config))


def _formula(item: ShoppingListItem) -> str:
    assert item.calculation
    return item.calculation.parcels[0].formula


# --- Geometry -----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("slope", "factor"), [(0, 1.0), (8, 1.0032), (12, 1.0072), (30, 1.044), (75, 1.25), (100, 1.4142)]
)
def test_slope_factor(slope: float, factor: float) -> None:
    result = _result(system="CERAMICA", slope_pct=slope).model_dump()
    assert result["slope_factor"] == factor
    assert result["projected_area_m2"] == 77
    assert result["sloped_area_m2"] == pytest.approx(77 * (1 + (slope / 100) ** 2) ** 0.5, abs=0.005)


@pytest.mark.parametrize(("eave", "projection"), [(0, 60), (0.5, 77), (1, 96)])
def test_the_eave_goes_on_the_four_sides(eave: float, projection: float) -> None:
    assert _result(system="CERAMICA", eave_m=eave).projected_area_m2 == projection


@pytest.mark.parametrize("waters", [1, 2, 4])
def test_waters_change_the_ridge_and_not_the_area(waters: Any) -> None:
    result = _result(system="CERAMICA", waters=waters, ridge_enabled=True, slope_pct=100)
    assert result.sloped_area_m2 == pytest.approx(77 * 2**0.5)
    # Four: (11 − 7) of ridge and four hips of 3,5 × √3
    assert result.ridge_length_m == pytest.approx({1: 0, 2: 11, 4: 4 + 4 * 3.5 * 3**0.5}[waters])
    informed = _result(system="CERAMICA", waters=waters, ridge_enabled=True, ridge_length_m=8.5)
    assert informed.ridge_length_m == 8.5


def test_sloped_area_informed() -> None:
    result = _result(system="METALICA", base="AREA", area_m2=80, ridge_enabled=True)
    assert (result.projected_area_m2, result.slope_factor, result.sloped_area_m2) == (None, None, 80)
    assert [m.model_dump() for m in result.materials] == [
        {"material": "Telha metálica", "text": "84 m²", "loss_pct": 5},
    ]


def test_defaults_follow_the_system() -> None:
    configs = [RoofConfig(system=s) for s in ("CERAMICA", "FIBROCIMENTO", "METALICA")]
    assert [(c.slope_pct, c.loss_pct, c.purlin_spacing_m) for c in configs] == [(30, 10, 1.8), (12, 5, 1.6), (8, 5, 1.6)]
    assert RoofConfig(system="METALICA", slope_pct=25).slope_pct == 25


# --- Coverings, woodwork and trims --------------------------------------------------------


def test_ceramic_with_woodwork_ridge_and_gutter() -> None:
    items = _items(CERAMIC)
    assert _bought(CERAMIC) == {
        "roof-ceramic": (1415, "telhas"),  # 77 × 1,04403 × 16 × 1,1 = 1.414,9
        "roof-ceramic-ridge": (37, "peças"),  # 11 × 3 × 1,1
        "roof-batten:3.0": (85, "barras 3,00 m"),
        "roof-rafter:4.0": (45, "barras 4,00 m"),
        "roof-purlin:4.0": (13, "barras 4,00 m"),
        "roof-gutter:barra:3.0": (9, "barras 3,00 m"),
    }
    assert _formula(items["roof-ceramic"]) == (
        "80,3904 m² inclinados ((10,00 + 2 × 0,50 de beiral) × (6,00 + 2 × 0,50 de beiral) = 77 m² de projeção"
        " × fator 1,044) × 16 un/m² × 1,1 = 1.414,8703 un"
    )
    assert _formula(items["roof-batten:3.0"]) == (
        "80,3904 m² inclinados × 2,8571 m/m² (galga de 0,35 m) × 1,1 = 252,6554 m"
    )
    assert _formula(items["roof-ceramic-ridge"]) == "11,00 m de cumeeira × 3 un/m × 1,1 = 36,3 un"
    parcel = items["roof-ceramic"].calculation
    assert parcel and (parcel.parcels[0].room_id, parcel.parcels[0].room_name) == (None, "Peça 0")
    assert parcel.rounding == "1.414,8703 → 1.415 telhas, arredondado para cima no total da obra"


def test_fibre_cement_uses_the_useful_area() -> None:
    items = _items({**SHEETS, "ridge_enabled": True, "ridge_length_m": 11})
    assert {k: (i.quantity, i.unit) for k, i in items.items()} == {
        "roof-sheet:1.1:2.44": (35, "chapas 1,10 × 2,44 m"),  # 77,55 ÷ (1,05 × 2,24) × 1,05
        "roof-sheet-ridge": (11, "peças"),
        "roof-sheet-fixer": (139, "parafusos"),
    }
    assert "(área útil de 1,05 × 2,24 m) × 1,05 = " in _formula(items["roof-sheet:1.1:2.44"])
    assert "(4 por chapa)" in _formula(items["roof-sheet-fixer"])


def test_metal_with_gutter_and_flashing() -> None:
    assert _bought(METAL) == {
        "roof-metal:simples:m2": (81.11, "m²"),
        "roof-metal-ridge:barra:3.0": (9, "barras 3,00 m"),
        "roof-metal-fixer": (325, "parafusos"),
        "roof-gutter:barra:3.0": (12, "barras 3,00 m"),  # its own loss, zero
        "roof-flashing:barra:3.0": (3, "barras 3,00 m"),
    }
    by_meter = _bought({
        **METAL, "metal_sale": "METRO", "metal_model": "TERMOACUSTICA", "ridge_sale": "METRO", "trim_sale": "METRO",
    })
    assert by_meter["roof-metal:termoacustica:metro:1.0"] == (81.11, "m")
    assert by_meter["roof-gutter:metro"] == (36, "m") and by_meter["roof-flashing:metro"] == (7, "m")


@pytest.mark.parametrize("spacing", [0.35, 0.3, 0.7])
def test_an_exact_division_buys_no_extra_bar(spacing: float) -> None:
    config = {
        "system": "CERAMICA", "base": "AREA", "area_m2": spacing * 120, "loss_pct": 0, "battens_enabled": True,
        "batten_spacing_m": spacing,
    }
    assert _bought(config)["roof-batten:3.0"] == (40, "barras 3,00 m")


def test_the_project_adds_up_the_same_products() -> None:
    small = {"system": "FIBROCIMENTO", "base": "AREA", "area_m2": 1.0, "loss_pct": 0}  # 0,43 sheet
    assert _bought(small, small)["roof-sheet:1.1:2.44"][0] == 1
    other = {**small, "sheet_length_m": 1.83}
    assert list(_bought(small, other)) == ["roof-sheet:1.1:1.83", "roof-sheet:1.1:2.44"]


def test_losses() -> None:
    config = {**CERAMIC, "loss_pct": 0, "wood_loss_pct": 20, "trim_loss_pct": 50}
    assert [d.loss_pct for d in roof_demands(RoofConfig(**config))] == [0, 0, 20, 20, 20, 50]
    assert {d.loss_pct for d in roof_demands(RoofConfig(**config), 7)} == {7}
    assert _bought(config, loss=10) == _bought(CERAMIC)


def test_keys_ignore_measures_and_coefficients() -> None:
    changed = {
        **CERAMIC, "length_m": 20, "slope_pct": 45, "tiles_un_m2": 24, "batten_spacing_m": 0.3, "loss_pct": 0,
    }
    assert set(_items(changed)) == set(_items(CERAMIC))
    assert "roof-batten:4.0" in _items({**CERAMIC, "batten_bar_m": 4})


# --- Next to the other stages -------------------------------------------------------------


def test_projects_without_a_roof_do_not_change() -> None:
    for template in PROJECT_TEMPLATES.values():
        rooms = [Room(id=str(i), project_id="p", **room_from_template(r)) for i, r in enumerate(template["rooms"])]
        before = build_shopping_list(_project(CONCRETE), rooms)
        assert "TELHADO" not in [s.stage for s in before.stages] and before.roof_note is None
        after = build_shopping_list(_project(CONCRETE, CERAMIC), rooms)
        assert [i for i in after.items if i.stage != "TELHADO"] == before.items
        assert after.cement_note == before.cement_note


def test_each_stage_has_only_its_own_warning() -> None:
    project = _project(CONCRETE, SHEETS)
    full = build_shopping_list(project, [])
    assert (full.structural_note, full.roof_note) == (STRUCTURAL_NOTE, ROOF_NOTE)
    assert STRUCTURAL_NOTE in (full.whatsapp_text or "") and ROOF_NOTE in (full.whatsapp_text or "")
    for stage, notes in (("CONCRETO", (STRUCTURAL_NOTE, None)), ("TELHADO", (None, ROOF_NOTE))):
        only = build_shopping_list(project, [], stage=stage)  # type: ignore[arg-type]
        assert (only.structural_note, only.roof_note) == notes


def test_whatsapp_in_the_singular_and_in_the_plural() -> None:
    small = {
        "system": "FIBROCIMENTO", "base": "AREA", "area_m2": 1, "fixers_enabled": True, "fixers_un_sheet": 0.5,
        "ridge_enabled": True, "ridge_length_m": 1, "purlins_enabled": True,
    }
    tile = {"system": "CERAMICA", "base": "AREA", "area_m2": 0.1, "tiles_un_m2": 1}
    text = _list(small, tile).whatsapp_text or ""
    for line in (
        "- Telha cerâmica: 1 telha", "- Telha de fibrocimento ondulada: 1 chapa de 1,10 × 2,44 m",
        "- Cumeeira de fibrocimento: 1 peça", "- Parafuso para telha de fibrocimento: 1 parafuso",
        "- Terça para telhado: 1 barra de 4,00 m",
    ):
        assert f"{line}\n" in text
    text = _list(CERAMIC, SHEETS).whatsapp_text or ""
    for line in (
        "- Telha cerâmica: 1.415 telhas", "- Telha de fibrocimento ondulada: 35 chapas de 1,10 × 2,44 m",
        "- Cumeeira cerâmica: 37 peças", "- Parafuso para telha de fibrocimento: 139 parafusos",
        "- Ripa para telhado: 85 barras de 3,00 m",
    ):
        assert f"{line}\n" in text


# --- API ----------------------------------------------------------------------------------


@pytest.fixture
def url(client: TestClient, admin_headers: dict[str, str]) -> str:
    created = client.post("/api/projects", headers=admin_headers, json={"name": "Casa", "usage_type": "REFORMA"})
    return f"/api/projects/{created.json()['id']}"


def _add(client: TestClient, headers: dict[str, str], url: str, config: Any, code: int = 201, **body: Any) -> Any:
    payload = {"element_type": "TELHADO", "name": "Telhado", "config": config, **body}
    resp = client.post(f"{url}/elements", headers=headers, json=payload)
    assert resp.status_code == code, resp.text
    return resp.json()


def test_crud_and_audit(client: TestClient, db_session: Session, admin_headers: dict[str, str], url: str) -> None:
    concrete = _add(client, admin_headers, url, CONCRETE, element_type="CONCRETO", name="Base")
    created = _add(client, admin_headers, url, CERAMIC)
    assert created["config"]["slope_pct"] == 30 and created["calculation"]["sloped_area_m2"] == 80.39
    assert created["calculation"]["materials"][0] == {
        "material": "Telha cerâmica", "text": "1.415 telhas", "loss_pct": 10,
    }
    one = f"{url}/elements/{created['id']}"
    changed = client.put(one, headers=admin_headers, json={"element_type": "TELHADO", "config": SHEETS}).json()
    assert (changed["name"], changed["config"]["system"]) == ("Telhado", "FIBROCIMENTO")
    detail = client.get(url, headers=admin_headers).json()
    assert detail["elements"] == [concrete, changed] and detail["element_count"] == 2

    # The type is fixed, and the settings are those of the saved type
    body = {"element_type": "CONCRETO", "name": "Outro", "config": CONCRETE}
    assert client.put(one, headers=admin_headers, json=body).status_code == 409
    for bad in ({"config": CONCRETE}, {"config": None}, {"name": "Outro", "config": {**SHEETS, "loss_pct": 51}}):
        resp = client.put(one, headers=admin_headers, json=bad)
        assert resp.status_code == 422 and resp.json()["detail"][0]["loc"][:2] == ["body", "config"]
    assert client.get(f"{url}/elements", headers=admin_headers).json() == [concrete, changed]

    assert client.delete(one, headers=admin_headers).status_code == 204
    assert client.get(url, headers=admin_headers).json()["elements"] == [concrete]
    audit_store.drain()
    events = db_session.query(AuditEvent).filter(AuditEvent.resource_id == created["id"]).order_by(AuditEvent.id)
    assert [e.event_type for e in events] == ["element_created", "element_updated", "element_deleted"]


@pytest.mark.parametrize(
    "change",
    [
        {"system": "PALHA"}, {"base": "X"}, {"waters": 3}, {"length_m": 0}, {"width_m": -1}, {"length_m": 501},
        {"eave_m": -0.1}, {"eave_m": 6}, {"slope_pct": -1}, {"slope_pct": 201}, {"area_m2": 0}, {"loss_pct": 51},
        {"loss_pct": -1}, {"tiles_un_m2": 0}, {"tiles_un_m2": 101}, {"batten_spacing_m": 0},
        {"rafter_spacing_m": 11}, {"purlin_spacing_m": -1}, {"batten_bar_m": 0}, {"rafter_bar_m": 13},
        {"wood_loss_pct": 51}, {"gutter_length_m": -1}, {"flashing_length_m": 2001}, {"trim_bar_m": 0},
        {"ridge_length_m": 0}, {"ridge_un_m": 0}, {"fixers_un_m2": 51}, {"metal_width_m": 0},
        {"length_m": 500, "width_m": 500},
        {"system": "FIBROCIMENTO", "side_overlap_m": 1.1},
        {"system": "FIBROCIMENTO", "sheet_length_m": 1.0, "end_overlap_m": 1.5},
    ],
)
def test_api_refuses_invalid_values(client: TestClient, admin_headers: dict[str, str], url: str, change: Any) -> None:
    _add(client, admin_headers, url, {**CERAMIC, **change}, 422)


@pytest.mark.parametrize("config", [None, {}, CONCRETE])
def test_api_refuses_settings_of_another_type(
    client: TestClient, admin_headers: dict[str, str], url: str, config: Any
) -> None:
    _add(client, admin_headers, url, config, 422)


def test_access_is_protected(
    client: TestClient, db_session: Session, admin_headers: dict[str, str], url: str
) -> None:
    one = f"{url}/elements/{_add(client, admin_headers, url, SHEETS)['id']}"
    db_session.add(User(
        email="outro@exemplo.com", full_name="Outra Pessoa", hashed_password=hash_password("SenhaForte123!"),
        role="user", is_active=True,
    ))
    db_session.commit()
    login = client.post("/api/auth/login", json={"email": "outro@exemplo.com", "password": "SenhaForte123!"})
    other = {"Authorization": f"Bearer {login.json()['access_token']}"}
    client.cookies.clear()
    body = {"element_type": "TELHADO", "name": "X", "config": SHEETS}
    for method, path in (("POST", f"{url}/elements"), ("PUT", one), ("DELETE", one)):
        json = None if method == "DELETE" else body
        assert client.request(method, path, json=json).status_code == 401
        assert client.request(method, path, json=json, headers=other).status_code == 403
        foreign = {**admin_headers, "Origin": "https://estranha.example"}
        assert client.request(method, path, json=json, headers=foreign).status_code == 403
    assert len(client.get(f"{url}/elements", headers=admin_headers).json()) == 1


def test_duplicating_copies_both_types_and_deleting_removes_them(
    client: TestClient, db_session: Session, admin_headers: dict[str, str], url: str
) -> None:
    _add(client, admin_headers, url, CERAMIC)
    _add(client, admin_headers, url, CONCRETE, element_type="CONCRETO")
    client.post(f"{url}/purchases/start", headers=admin_headers)
    original = client.get(url, headers=admin_headers).json()["elements"]
    copy = client.post(f"{url}/duplicate", headers=admin_headers).json()
    assert [(e["element_type"], e["config"], e["calculation"]) for e in copy["elements"]] == [
        (e["element_type"], e["config"], e["calculation"]) for e in original
    ]
    purchases = client.get(f"/api/projects/{copy['id']}/purchases", headers=admin_headers).json()
    assert purchases["started_at"] is None
    assert client.delete(url, headers=admin_headers).status_code == 204
    assert db_session.query(ProjectElement.project_id).distinct().all() == [(copy["id"],)]


# --- Outputs and purchases ----------------------------------------------------------------


def test_exports(client: TestClient, admin_headers: dict[str, str], url: str) -> None:
    for config in (CERAMIC, SHEETS, METAL):
        _add(client, admin_headers, url, config)
    for query, expected in (("", True), ("?stage=TELHADO", True), ("?stage=ALVENARIA", False)):
        content = client.get(f"{url}/export/csv{query}", headers=admin_headers).content.decode("utf-8-sig")
        rows = list(csv.reader(io.StringIO(content), delimiter=";"))
        table = [row for row in rows if row and row[0] == "Telhado e Cobertura"]
        assert bool(table) is expected and {len(row) for row in table} <= {6}
        assert ([ROOF_NOTE] in rows) is expected
        assert client.get(f"{url}/export/pdf{query}", headers=admin_headers).content.startswith(b"%PDF-")


def test_buying_what_is_suggested_closes_every_item(
    client: TestClient, admin_headers: dict[str, str], url: str
) -> None:
    for config in (CERAMIC, SHEETS, METAL, {**METAL, "metal_sale": "METRO", "trim_sale": "METRO"}):
        _add(client, admin_headers, url, config)
    items = client.get(f"{url}/shopping-list", headers=admin_headers).json()["items"]
    client.post(f"{url}/purchases/start", headers=admin_headers)
    for item in items:
        body = {"item_key": item["item_key"], "quantity": str(item["quantity"])}
        summary = client.post(f"{url}/purchases/entries", headers=admin_headers, json=body).json()
    assert len(summary["items"]) == len(items) == 15
    assert {(i["status"], i["excess"]) for i in summary["items"]} == {("COMPRADO", "0")}
    assert summary["diverged"] is False and [s["stage"] for s in summary["stages"]] == ["TELHADO"]


def test_an_older_version_fails_only_in_the_purchases(
    client: TestClient, db_session: Session, admin_headers: dict[str, str], url: str
) -> None:
    """The same as in a rollback with TELHADO in the budget: the README tells how to avoid it."""
    _add(client, admin_headers, url, SHEETS)
    client.post(f"{url}/purchases/start", headers=admin_headers)
    assert {s for (s,) in db_session.query(PurchaseItem.stage)} == {"TELHADO"}
    db_session.query(PurchaseItem).update({"stage": "ETAPA_FUTURA"})
    db_session.commit()
    with pytest.raises(ValidationError):
        client.get(f"{url}/purchases", headers=admin_headers)
    assert client.get(f"{url}/shopping-list", headers=admin_headers).status_code == 200
