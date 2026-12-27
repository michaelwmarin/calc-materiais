"""Concrete and the table of elements outside the rooms: volumes, materials, API, outputs and purchases."""

import csv
import io
from typing import Any

from fastapi.testclient import TestClient
from pydantic import ValidationError
import pytest
from sqlalchemy import text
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
from app.schemas.element import ConcreteConfig, ConcreteResult
from app.services.aggregator import build_shopping_list
from app.services.concrete import STRUCTURAL_NOTE, calculate_concrete, describe_measures
from app.services.rooms import room_from_template
from app.services.templates import PROJECT_TEMPLATES

FOOTING = {"shape": "SAPATA", "length_m": 0.8, "width_m": 0.8, "height_m": 0.5, "quantity": 4}  # 1,28 m³
BEAM = {"shape": "VIGA", "width_m": 0.2, "height_m": 0.3, "length_m": 20.0}  # 1,2 m³
SLAB = {"shape": "LAJE", "area_m2": 50.0, "thickness_mm": 100.0, "supply": "USINADO"}  # 5 m³
KEY = "concreto:"
CEMENT, SAND, GRAVEL = f"{KEY}concrete-cement", f"{KEY}concrete-sand", f"{KEY}concrete-gravel"
READY = f"{KEY}ready-mix"
WALL = {
    "name": "Muro", "surface_type": "MURO", "width_m": 0.14, "length_m": 25.0, "ceiling_height_m": 1.0,
    "openings_area_m2": 0.0, "masonry_config": {"enabled": True},
}


def _project(*configs: dict[str, Any]) -> Project:
    project = Project(id="p", owner_id="u", name="Casa", usage_type="REFORMA")
    for i, config in enumerate(configs):
        project.elements.append(
            ProjectElement(id=str(i), element_type="CONCRETO", name=f"Elemento {i}", config=config)
        )
    return project


def _list(
    *configs: dict[str, Any], rooms: list[Room] | None = None, loss: float | None = None
) -> ShoppingListResponse:
    return build_shopping_list(_project(*configs), rooms or [], loss)


def _items(*configs: dict[str, Any], loss: float | None = None) -> dict[str | None, ShoppingListItem]:
    return {i.item_key: i for i in _list(*configs, loss=loss).items}


def _result(loss: float | None = None, **config: Any) -> ConcreteResult:
    return calculate_concrete(ConcreteConfig(**config), loss)


def _formulas(item: ShoppingListItem) -> list[str]:
    assert item.calculation
    return [parcel.formula for parcel in item.calculation.parcels]


def _wall() -> Room:
    return Room(id="r", project_id="p", **WALL)


# --- Volumes ------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("config", "volume", "measures"),
    [
        (FOOTING, 1.28, "0,80 × 0,80 × 0,50 m × 4 un"),
        ({"shape": "PILAR", "length_m": 0.2, "width_m": 0.15, "height_m": 2.8, "quantity": 6}, 0.504,
         "0,20 × 0,15 × 2,80 m × 6 un"),
        (BEAM, 1.2, "0,20 × 0,30 × 20,00 m"),
        (SLAB, 5.0, "50,00 m² × 100 mm"),
        ({"shape": "LAJE", "length_m": 5, "width_m": 4, "thickness_mm": 80, "quantity": 2}, 3.2,
         "5,00 × 4,00 m × 80 mm × 2 un"),
        ({"shape": "VOLUME", "volume_m3": 2.5}, 2.5, None),
        ({"shape": "VOLUME", "volume_m3": 2.5, "quantity": 3}, 7.5, "2,50 m³ × 3 un"),
    ],
)
def test_volume_of_every_shape(config: dict[str, Any], volume: float, measures: str | None) -> None:
    assert _result(**config).volume_m3 == volume
    assert describe_measures(ConcreteConfig(**config)) == measures


@pytest.mark.parametrize(
    ("mix", "cement", "sand", "gravel"),
    [("1:2:3", 350, 0.49, 0.74), ("1:2,5:3,5", 295, 0.52, 0.73), ("1:3:4", 255, 0.54, 0.72), ("CUSTOM", 400, 0.6, 0.8)],
)
def test_materials_of_every_mix(mix: Any, cement: float, sand: float, gravel: float) -> None:
    own = {"cement_kg_m3": 400, "sand_m3_m3": 0.6, "gravel_m3_m3": 0.8}  # ignored by the ready mixes
    result = _result(shape="VOLUME", volume_m3=2, mix=mix, loss_pct=0, **own)
    assert (result.cement_kg, result.sand_m3, result.gravel_m3) == (2 * cement, 2 * sand, 2 * gravel)
    assert result.water_liters == pytest.approx(2 * cement * 0.6)


def test_ready_mixed_concrete_takes_no_materials() -> None:
    result = _result(**SLAB)
    assert (result.volume_m3, result.volume_with_loss_m3) == (5, 5.25)
    assert (result.cement_kg, result.sand_m3, result.gravel_m3, result.water_liters) == (0, 0, 0, 0)


# --- Shopping list ------------------------------------------------------------------------


def test_projects_without_elements_do_not_change() -> None:
    for template in PROJECT_TEMPLATES.values():
        rooms = [Room(id=str(i), project_id="p", **room_from_template(r)) for i, r in enumerate(template["rooms"])]
        shopping = _list(rooms=rooms)
        assert "CONCRETO" not in [s.stage for s in shopping.stages]
        assert shopping.structural_note is None and STRUCTURAL_NOTE not in (shopping.whatsapp_text or "")
        with_concrete = _list(FOOTING, rooms=rooms)
        assert [i for i in with_concrete.items if i.stage != "CONCRETO"] == shopping.items


def test_the_project_adds_up_every_element() -> None:
    items = _items(FOOTING, BEAM, SLAB)
    assert {key: (i.quantity, i.unit) for key, i in items.items()} == {
        CEMENT: (19, "sacos 50 kg"),  # (1,344 + 1,26) × 350 = 911,4 kg
        SAND: (1.28, "m³"),
        GRAVEL: (1.93, "m³"),
        READY: (5.5, "m³"),
    }
    assert _formulas(items[CEMENT]) == [
        "1,28 m³ (0,80 × 0,80 × 0,50 m × 4 un) × 350 kg/m³ × 1,05 = 470,4 kg",
        "1,2 m³ (0,20 × 0,30 × 20,00 m) × 350 kg/m³ × 1,05 = 441 kg",
    ]
    assert _formulas(items[READY]) == ["5 m³ (50,00 m² × 100 mm) × 1,05 = 5,25 m³"]
    memory = items[READY].calculation
    assert memory and memory.rounding == (
        "Pedido em passos de 0,5 m³: 5,25 → 5,5 m³, arredondado para cima no total da obra"
    )
    assert [(p.room_id, p.room_name) for p in memory.parcels] == [(None, "Elemento 2")]


@pytest.mark.parametrize(("volume", "count", "order"), [(0.5, 1, 0.5), (0.1, 3, 0.5), (0.26, 2, 1.0), (7, 1, 7.0)])
def test_ready_mix_rounds_the_total_to_half_a_cubic_meter(volume: float, count: int, order: float) -> None:
    config = {"shape": "VOLUME", "volume_m3": volume, "supply": "USINADO", "loss_pct": 0}
    assert _items(*[config] * count)[READY].quantity == order


def test_bags_round_once_for_the_whole_project() -> None:
    config = {"shape": "VOLUME", "volume_m3": 0.2, "loss_pct": 0}  # 70 kg: 2 bags alone, 5,6 for four
    assert _result(**config).cement_bags_50kg == 2
    assert _items(*[config] * 4)[CEMENT].quantity == 6


def test_the_global_loss_replaces_the_own_one() -> None:
    assert _result(loss=20, **FOOTING) == _result(**FOOTING, loss_pct=20)
    assert _items(SLAB, loss=0)[READY].quantity == 5


def test_water_is_only_in_the_memory() -> None:
    shopping = _list(FOOTING)
    cement = shopping.items[0].calculation
    assert cement and cement.water_note and "282,2 L" in cement.water_note and "concreto" in cement.water_note
    assert not any("gua" in i.material for i in shopping.items)
    assert "gua estimada" not in (shopping.whatsapp_text or "")


def test_sand_bulking_changes_only_the_sand() -> None:
    base = _items(FOOTING)
    assert _items({**FOOTING, "sand_bulking_pct": 0}) == base
    damp = _items({**FOOTING, "sand_bulking_pct": 25})
    before, after = base.pop(SAND).calculation, damp.pop(SAND).calculation
    assert damp == base
    assert before and after
    assert after.unrounded_quantity == pytest.approx(before.unrounded_quantity * 1.25, abs=1e-4)
    assert "de inchamento" not in before.parcels[0].formula
    assert "0,49 m³/m³ × 1,25 de inchamento" in after.parcels[0].formula
    assert before.sand_note and before.sand_note.startswith("Inchamento da areia: 0%, o traço-base, sem correção.")
    assert after.sand_note and "aumenta só o volume da areia" in after.sand_note
    assert all("umidade e a granulometria" in note for note in (before.sand_note, after.sand_note))
    # Custom mixes follow it too, and the ready mix has no sand
    custom = {"mix": "CUSTOM", "sand_m3_m3": 0.6, "volume_m3": 1, "shape": "VOLUME", "loss_pct": 0}
    assert _result(**custom, sand_bulking_pct=40).sand_m3 == pytest.approx(0.84)
    assert _result(**SLAB, sand_bulking_pct=40) == _result(**SLAB)


def test_the_purpose_is_only_a_text() -> None:
    for config, label in ((BEAM, "Verga ou contraverga"), (SLAB, "Calçada ou piso externo")):
        purpose = "VERGA" if config is BEAM else "CALCADA"
        plain, named = _list(config), _list({**config, "purpose": purpose})
        assert [(i.item_key, i.quantity) for i in named.items] == [(i.item_key, i.quantity) for i in plain.items]
        assert named.structural_note == STRUCTURAL_NOTE
        assert named.items[0].calculation
        assert named.items[0].calculation.parcels[0].room_name == f"Elemento 0 ({label})"


@pytest.mark.parametrize(
    ("shape", "purpose", "valid"),
    [
        ("VIGA", "VERGA", True), ("VOLUME", "VERGA", True), ("LAJE", "VERGA", False), ("SAPATA", "VERGA", False),
        ("LAJE", "CALCADA", True), ("VOLUME", "CALCADA", True), ("VIGA", "CALCADA", False),
        ("PILAR", "CALCADA", False), ("VIGA", "OUTRA", False),
    ],
)
def test_the_purpose_fits_the_shape(
    client: TestClient, admin_headers: dict[str, str], url: str, shape: str, purpose: str, valid: bool
) -> None:
    created = _add(client, admin_headers, url, {"shape": shape, "purpose": purpose}, 201 if valid else 422)
    if valid:
        assert (created["config"]["shape"], created["config"]["purpose"]) == (shape, purpose)


@pytest.mark.parametrize(("pct", "code"), [(-0.1, 422), (0, 201), (40, 201), (40.1, 422)])
def test_bulking_limits(client: TestClient, admin_headers: dict[str, str], url: str, pct: float, code: int) -> None:
    _add(client, admin_headers, url, {"sand_bulking_pct": pct}, code)


def test_the_cement_note_counts_only_what_is_mixed_on_site() -> None:
    both = _list(FOOTING, rooms=[_wall()])
    note = both.cement_note or ""
    assert note.startswith("Cimento da obra inteira (concreto e estrutura + alvenaria): 11 sacos de 50 kg")
    assert note in (both.whatsapp_text or "")
    hints = {s.stage: s.cement_hint for s in both.stages}
    assert "Alvenaria (2 sacos" in (hints["CONCRETO"] or "") and "Concreto e Estrutura (10" in (hints["ALVENARIA"] or "")
    ready = _list(SLAB, rooms=[_wall()])
    assert ready.cement_note is None and [s.cement_hint for s in ready.stages] == [None, None]


def test_the_structural_note_goes_only_with_the_concrete() -> None:
    project = _project(SLAB)
    full = build_shopping_list(project, [_wall()])
    only = build_shopping_list(project, [_wall()], stage="CONCRETO")
    other = build_shopping_list(project, [_wall()], stage="ALVENARIA")
    assert full.structural_note == only.structural_note == STRUCTURAL_NOTE
    assert STRUCTURAL_NOTE in (full.whatsapp_text or "") and STRUCTURAL_NOTE in (only.whatsapp_text or "")
    assert other.structural_note is None and STRUCTURAL_NOTE not in (other.whatsapp_text or "")


def test_keys_ignore_measures_mix_and_loss() -> None:
    assert set(_items(FOOTING, {**BEAM, "mix": "1:3:4", "loss_pct": 0}, SLAB)) == {CEMENT, SAND, GRAVEL, READY}


# --- API ----------------------------------------------------------------------------------


@pytest.fixture
def url(client: TestClient, admin_headers: dict[str, str]) -> str:
    created = client.post("/api/projects", headers=admin_headers, json={"name": "Casa", "usage_type": "REFORMA"})
    return f"/api/projects/{created.json()['id']}"


def _add(client: TestClient, headers: dict[str, str], url: str, config: Any, code: int = 201, **body: Any) -> Any:
    payload = {"element_type": "CONCRETO", "name": " Sapatas ", "config": config, **body}
    resp = client.post(f"{url}/elements", headers=headers, json=payload)
    assert resp.status_code == code, resp.text
    return resp.json()


def test_crud_and_audit(
    client: TestClient, db_session: Session, admin_headers: dict[str, str], url: str
) -> None:
    created = _add(client, admin_headers, url, FOOTING)
    assert created["name"] == "Sapatas" and created["calculation"]["volume_m3"] == 1.28
    one = f"{url}/elements/{created['id']}"
    renamed = client.put(one, headers=admin_headers, json={"name": "Bases"}).json()
    assert renamed["name"] == "Bases" and renamed["config"] == created["config"]
    changed = client.put(one, headers=admin_headers, json={"config": BEAM}).json()
    assert changed["name"] == "Bases" and changed["calculation"]["volume_m3"] == 1.2

    detail = client.get(url, headers=admin_headers).json()
    assert detail["elements"] == client.get(f"{url}/elements", headers=admin_headers).json() == [changed]
    assert detail["element_count"] == client.get("/api/projects", headers=admin_headers).json()[0]["element_count"] == 1

    assert client.delete(one, headers=admin_headers).status_code == 204
    assert client.delete(one, headers=admin_headers).status_code == 404
    assert client.get(url, headers=admin_headers).json()["elements"] == []
    audit_store.drain()
    events = db_session.query(AuditEvent).filter(AuditEvent.event_type.like("element%")).order_by(AuditEvent.id)
    assert [(e.event_type, e.resource_type, e.resource_id, e.resource_label) for e in events] == [
        ("element_created", "element", created["id"], "Sapatas"),
        ("element_updated", "element", created["id"], "Bases"),
        ("element_updated", "element", created["id"], "Bases"),
        ("element_deleted", "element", created["id"], "Bases"),
    ]
    assert {str(e.details) for e in events} == {str({"project_id": url.rsplit("/", 1)[1]})}


@pytest.mark.parametrize(
    "config",
    [
        {"shape": "CUBO"}, {"quantity": 0}, {"quantity": 1.5}, {"quantity": 1001}, {"length_m": 0}, {"width_m": -1},
        {"height_m": 501}, {"thickness_mm": 9}, {"thickness_mm": 2001}, {"area_m2": 0}, {"volume_m3": 0},
        {"supply": "OUTRO"}, {"mix": "1:1:1"}, {"cement_kg_m3": 0}, {"cement_kg_m3": 801}, {"sand_m3_m3": -0.1},
        {"gravel_m3_m3": 2.1}, {"loss_pct": 51}, {"length_m": 100, "width_m": 100, "height_m": 2}, None,
    ],
)
def test_api_refuses_invalid_values(client: TestClient, admin_headers: dict[str, str], url: str, config: Any) -> None:
    _add(client, admin_headers, url, config, 422)


@pytest.mark.parametrize("body", [{"name": "  "}, {"name": "x" * 141}, {"element_type": "OUTRO"}])
def test_api_refuses_invalid_elements(
    client: TestClient, admin_headers: dict[str, str], url: str, body: dict[str, Any]
) -> None:
    _add(client, admin_headers, url, FOOTING, 422, **body)


def test_access_is_protected(
    client: TestClient, db_session: Session, admin_headers: dict[str, str], url: str
) -> None:
    one = f"{url}/elements/{_add(client, admin_headers, url, FOOTING)['id']}"
    db_session.add(User(
        email="outro@exemplo.com", full_name="Outra Pessoa", hashed_password=hash_password("SenhaForte123!"),
        role="user", is_active=True,
    ))
    db_session.commit()
    login = client.post("/api/auth/login", json={"email": "outro@exemplo.com", "password": "SenhaForte123!"})
    other = {"Authorization": f"Bearer {login.json()['access_token']}"}
    client.cookies.clear()
    body = {"element_type": "CONCRETO", "name": "X", "config": FOOTING}
    calls = [("GET", f"{url}/elements"), ("POST", f"{url}/elements"), ("PUT", one), ("DELETE", one)]
    for method, path in calls:
        json = None if method in ("GET", "DELETE") else body
        assert client.request(method, path, json=json).status_code == 401
        assert client.request(method, path, json=json, headers=other).status_code == 403
        if method != "GET":
            foreign = {**admin_headers, "Origin": "https://estranha.example"}
            assert client.request(method, path, json=json, headers=foreign).status_code == 403

    # An element is reached only through its own project
    mine = client.post("/api/projects", headers=other, json={"name": "Minha", "usage_type": "REFORMA"}).json()["id"]
    wrong = one.replace(url, f"/api/projects/{mine}")
    assert client.put(wrong, headers=other, json={"name": "X"}).status_code == 404
    assert client.delete(wrong, headers=other).status_code == 404
    assert [e["name"] for e in client.get(f"{url}/elements", headers=admin_headers).json()] == ["Sapatas"]


def test_duplicating_copies_the_elements_and_deleting_removes_them(
    client: TestClient, db_session: Session, admin_headers: dict[str, str], url: str
) -> None:
    for name, config in (("B", FOOTING), ("A", SLAB)):
        _add(client, admin_headers, url, config, name=name)
    client.post(f"{url}/purchases/start", headers=admin_headers)
    original = client.get(url, headers=admin_headers).json()["elements"]
    copy = client.post(f"{url}/duplicate", headers=admin_headers).json()

    def content(elements: list[dict[str, Any]]) -> list[Any]:
        return [(e["element_type"], e["name"], e["config"], e["calculation"]) for e in elements]

    assert content(copy["elements"]) == content(original)
    assert not {e["id"] for e in copy["elements"]} & {e["id"] for e in original}
    bought = client.get(f"/api/projects/{copy['id']}/purchases", headers=admin_headers).json()
    assert bought["started_at"] is None and bought["items"] == []

    assert client.delete(url, headers=admin_headers).status_code == 204
    left = db_session.query(ProjectElement.project_id).distinct().all()
    assert left == [(copy["id"],)]


def test_a_type_of_a_newer_version_is_left_alone(
    client: TestClient, db_session: Session, admin_headers: dict[str, str], url: str
) -> None:
    """After a rollback from the version with the roof, this one still opens the project and keeps the row."""
    _add(client, admin_headers, url, FOOTING)
    db_session.add(ProjectElement(
        project_id=url.rsplit("/", 1)[1], element_type="ETAPA_FUTURA", name="Telhado", config={"a": 1}
    ))
    db_session.commit()
    detail = client.get(url, headers=admin_headers).json()
    assert [e["name"] for e in detail["elements"]] == ["Sapatas"] and detail["element_count"] == 1
    for path in ("/shopping-list", "/export/pdf", "/export/csv"):
        assert client.get(url + path, headers=admin_headers).status_code == 200
    copy = client.post(f"{url}/duplicate", headers=admin_headers).json()["id"]
    assert db_session.query(ProjectElement).filter_by(project_id=copy).count() == 2


def test_the_table_is_required(
    client: TestClient, db_session: Session, admin_headers: dict[str, str], url: str
) -> None:
    """The migration 0007 goes before this code: without the table, no project opens."""
    db_session.execute(text("DROP TABLE project_elements"))
    db_session.commit()
    with pytest.raises(Exception, match="project_elements"):
        client.get(url, headers=admin_headers)


# --- Outputs and purchases ----------------------------------------------------------------


def test_every_output(client: TestClient, admin_headers: dict[str, str], url: str) -> None:
    for config in (FOOTING, BEAM, SLAB):
        _add(client, admin_headers, url, config)
    client.post(f"{url}/rooms", headers=admin_headers, json=WALL)
    shopping = client.get(f"{url}/shopping-list?stage=CONCRETO", headers=admin_headers).json()
    assert shopping["whatsapp_text"] == (
        "*Lista de materiais*\n"
        "Obra: *Casa*\n"
        "Etapa: *Concreto e Estrutura*\n"
        "\n"
        "- Cimento Portland (concreto): 19 sacos de 50 kg\n"
        "- Areia média lavada (concreto): 1,28 m³\n"
        "- Brita (concreto): 1,93 m³\n"
        "- Concreto usinado: 5,5 m³\n"
        "\n"
        f"{STRUCTURAL_NOTE}\n"
        "\n"
        "Quantidades já com a margem de perda."
    )
    for query, expected in (("", True), ("?stage=CONCRETO", True), ("?stage=ALVENARIA", False)):
        content = client.get(f"{url}/export/csv{query}", headers=admin_headers).content.decode("utf-8-sig")
        rows = list(csv.reader(io.StringIO(content), delimiter=";"))
        table = [row for row in rows if row and row[0] == "Concreto e Estrutura"]
        assert len(table) == (4 if expected else 0) and {len(row) for row in table} <= {6}
        assert ([STRUCTURAL_NOTE] in rows) is expected
        assert client.get(f"{url}/export/pdf{query}", headers=admin_headers).content.startswith(b"%PDF-")


def test_one_bag_is_singular() -> None:
    text_ = _list({"shape": "VOLUME", "volume_m3": 0.1}).whatsapp_text or ""
    assert "- Cimento Portland (concreto): 1 saco de 50 kg\n" in text_


def test_buying_what_is_suggested_closes_every_item(
    client: TestClient, admin_headers: dict[str, str], url: str
) -> None:
    for config in (FOOTING, SLAB):
        _add(client, admin_headers, url, config)
    shopping = client.get(f"{url}/shopping-list", headers=admin_headers).json()
    client.post(f"{url}/purchases/start", headers=admin_headers)
    for item in shopping["items"]:
        body = {"item_key": item["item_key"], "quantity": str(item["quantity"])}
        summary = client.post(f"{url}/purchases/entries", headers=admin_headers, json=body).json()
    assert {(i["status"], i["excess"]) for i in summary["items"]} == {("COMPRADO", "0")}
    assert summary["diverged"] is False and [s["stage"] for s in summary["stages"]] == ["CONCRETO"]


def test_an_older_version_fails_only_in_the_purchases(
    client: TestClient, db_session: Session, admin_headers: dict[str, str], url: str
) -> None:
    """The same as in a rollback with CONCRETO in the budget: the README tells how to avoid it."""
    _add(client, admin_headers, url, FOOTING)
    client.post(f"{url}/purchases/start", headers=admin_headers)
    assert {s for (s,) in db_session.query(PurchaseItem.stage)} == {"CONCRETO"}
    db_session.query(PurchaseItem).update({"stage": "ETAPA_FUTURA"})
    db_session.commit()
    with pytest.raises(ValidationError):
        client.get(f"{url}/purchases", headers=admin_headers)
    assert client.get(f"{url}/shopping-list", headers=admin_headers).status_code == 200
