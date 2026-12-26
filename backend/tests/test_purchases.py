"""Purchases (Orçado × Comprado): frozen budget, partial purchases, deviations, permissions and audit."""

from datetime import date, timedelta
from decimal import Decimal
from typing import Any

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.core.audit_store import audit_store
from app.core.security import hash_password
from app.models.audit_event import AuditEvent
from app.models.purchase import PurchaseEntry, PurchaseItem, PurchasePlan
from app.models.user import User

WALL = {
    "name": "Muro", "surface_type": "MURO", "width_m": 0.14, "length_m": 25.0, "ceiling_height_m": 1.0,
    "masonry_config": {"enabled": True, "loss_pct": 0.0},
}
BATHROOM = {
    "name": "Banheiro", "width_m": 2.0, "length_m": 2.5, "ceiling_height_m": 2.7, "openings_area_m2": 1.5,
    "tiling_config": {"enabled": True, "wall_enabled": True, "box_area_m2": 2.0, "wall_box_area_m2": 1.5},
}
BLOCKS = "alvenaria:blocks:ceramico-9x19x19"
CEMENT = "alvenaria:masonry-cement"
SAND = "alvenaria:masonry-sand"
FLOOR = "pisos-azulejos:tiles:floor:reto:2.0"
WALL_TILES = "pisos-azulejos:tiles:wall:reto:1.5"


class Api:
    """The purchases of one project, as its owner."""

    def __init__(self, client: TestClient, headers: dict[str, str], project: dict[str, Any]) -> None:
        self.client, self.headers, self.project = client, headers, project
        self.base = f"/api/projects/{project['id']}"
        self.url = f"{self.base}/purchases"

    def call(self, method: str, path: str = "", *, code: int = 200, **body: Any) -> dict[str, Any]:
        resp = self.client.request(method, self.url + path, headers=self.headers, json=body or None)
        assert resp.status_code == code, resp.text
        return resp.json()

    def buy(self, item_key: str, code: int = 201, **body: Any) -> dict[str, Any]:
        return self.call("POST", "/entries", code=code, item_key=item_key, **body)

    def change_room(self, index: int, **body: Any) -> None:
        room = self.project["rooms"][index]["id"]
        resp = self.client.put(f"{self.base}/rooms/{room}", headers=self.headers, json=body)
        assert resp.status_code == 200, resp.text


def _item(summary: dict[str, Any], key: str) -> dict[str, Any]:
    return next(i for i in summary["items"] if i["item_key"] == key)


@pytest.fixture
def foreign_keys(db_session: Session) -> None:
    """SQLite only enforces them, and ON DELETE CASCADE, when asked to; PostgreSQL always does."""
    db_session.execute(text("PRAGMA foreign_keys=ON"))
    assert db_session.scalar(text("PRAGMA foreign_keys")) == 1


@pytest.fixture
def api(client: TestClient, admin_headers: dict[str, str], foreign_keys: None) -> Api:
    body = {"name": "Casa", "usage_type": "REFORMA"}
    url = f"/api/projects/{client.post('/api/projects', headers=admin_headers, json=body).json()['id']}"
    for room in (WALL, BATHROOM):
        assert client.post(f"{url}/rooms", headers=admin_headers, json=room).status_code == 201
    return Api(client, admin_headers, client.get(url, headers=admin_headers).json())


@pytest.fixture
def started(api: Api) -> Api:
    api.call("POST", "/start", code=201)
    return api


# --- Item key -----------------------------------------------------------------------------


def test_item_keys_are_stable_and_unique(api: Api) -> None:
    def keys() -> list[str]:
        resp = api.client.get(f"{api.base}/shopping-list", headers=api.headers).json()
        return [i["item_key"] for i in resp["items"]]

    before = keys()
    assert len(set(before)) == len(before)
    assert {BLOCKS, CEMENT, SAND, FLOOR, WALL_TILES} <= set(before)
    # Quantities, losses and the technical reserve do not change the identity...
    api.change_room(0, length_m=40.0)
    api.change_room(1, tiling_config={**BATHROOM["tiling_config"], "floor_reserve_boxes": 3, "loss_pct": 20.0})
    assert keys() == before
    # ...but another box size is another product, and only on that surface
    api.change_room(1, tiling_config={**BATHROOM["tiling_config"], "box_area_m2": 2.2})
    assert set(keys()) ^ set(before) == {FLOOR, "pisos-azulejos:tiles:floor:reto:2.2"}


# --- Frozen budget ------------------------------------------------------------------------


def test_starting_freezes_the_list(api: Api) -> None:
    assert api.call("GET") == {
        "project_id": api.project["id"], "started_at": None, "budgeted_at": None, "diverged": False,
        "changes": [], "totals": None, "stages": [], "items": [],
    }
    summary = api.call("POST", "/start", code=201)
    shopping = api.client.get(f"{api.base}/shopping-list", headers=api.headers).json()
    assert [
        (i["item_key"], i["stage"], i["material"], i["unit"], i["packaging_note"], float(i["budgeted"]))
        for i in summary["items"]
    ] == [
        (i["item_key"], i["stage"], i["material"], i["unit"], i["packaging_note"], i["quantity"])
        for i in shopping["items"]
    ]
    assert _item(summary, BLOCKS)["budgeted"] == "625"
    assert _item(summary, SAND)["budgeted"] == "0.35"
    assert {i["status"] for i in summary["items"]} == {"PENDENTE"}
    assert summary["started_at"] and not summary["diverged"]
    assert summary["totals"]["planned_total"] is None and summary["totals"]["value_deviation"] is None
    assert api.call("POST", "/start", code=409)["detail"] == "As compras desta obra já foram iniciadas."


def test_nothing_to_buy_does_not_start(client: TestClient, admin_headers: dict[str, str]) -> None:
    project = client.post("/api/projects", headers=admin_headers, json={"name": "Vazia"}).json()
    empty = Api(client, admin_headers, project)
    assert "Não há materiais" in empty.call("POST", "/start", code=409)["detail"]
    # And nothing can be changed before starting
    for method, path, body in (
        ("POST", "/refresh", {}),
        ("POST", "/entries", {"item_key": BLOCKS, "quantity": "1"}),
        ("PATCH", f"/items/{BLOCKS}", {"checked": True}),
        ("DELETE", "/entries/x", {}),
    ):
        assert "ainda não foram iniciadas" in empty.call(method, path, code=409, **body)["detail"]


def test_budget_does_not_follow_the_rooms_until_refreshed(started: Api) -> None:
    started.buy(BLOCKS, quantity="100", unit_price="1.10")
    started.buy(FLOOR, quantity="2", total_paid="150")
    started.call("PATCH", f"/items/{BLOCKS}", planned_unit_price="1.25")
    started.call("PATCH", f"/items/{WALL_TILES}", planned_unit_price="60")

    started.change_room(0, length_m=40.0)
    started.change_room(
        1, tiling_config={**BATHROOM["tiling_config"], "box_area_m2": 2.2, "wall_enabled": False}
    )
    summary = started.call("GET")
    assert summary["diverged"] is True
    assert _item(summary, BLOCKS)["budgeted"] == "625"
    changes = {c["item_key"]: (c["budgeted"], c["current"]) for c in summary["changes"]}
    assert changes[BLOCKS] == ("625", "1000")
    assert changes[FLOOR] == ("3", None) and changes[WALL_TILES] == ("17", None)
    assert changes["pisos-azulejos:tiles:floor:reto:2.2"] == (None, "3")

    summary = started.call("POST", "/refresh")
    assert not summary["diverged"] and summary["changes"] == []
    blocks = _item(summary, BLOCKS)
    assert (blocks["budgeted"], blocks["purchased"], blocks["planned_unit_price"]) == ("1000", "100", "1.25")
    # Out of the calculation: kept with its purchase, or gone when nothing was bought
    floor = _item(summary, FLOOR)
    assert (floor["in_budget"], floor["budgeted"], floor["excess"], floor["spent"]) == (False, "0", "2", "150.00")
    assert WALL_TILES not in {i["item_key"] for i in summary["items"]}
    # Without its last purchase, the orphan has no reason to stay
    summary = started.call("DELETE", f"/entries/{floor['entries'][0]['id']}")
    assert FLOOR not in {i["item_key"] for i in summary["items"]}
    assert summary["diverged"] is False


def test_orphan_returns_to_the_budget_with_its_purchases(started: Api) -> None:
    started.buy(FLOOR, quantity="2")
    started.change_room(1, tiling_config={"enabled": False})
    started.call("POST", "/refresh")
    started.change_room(1, tiling_config=BATHROOM["tiling_config"])
    assert started.call("GET")["diverged"] is True
    floor = _item(started.call("POST", "/refresh"), FLOOR)
    assert (floor["in_budget"], floor["budgeted"], floor["remaining"]) == (True, "3", "1")


# --- Purchases ----------------------------------------------------------------------------


def test_partial_purchases_add_up_without_float_noise(started: Api) -> None:
    def sand() -> tuple[str, str, str, str, bool]:
        item = _item(started.call("GET"), SAND)
        return item["purchased"], item["remaining"], item["excess"], item["status"], item["done"]

    # As floats, 0.1 + 0.2 + 0.05 is 0.35000000000000003
    started.buy(SAND, quantity=0.1)
    started.buy(SAND, quantity="0.2")
    assert sand() == ("0.3", "0.05", "0", "PARCIAL", False)
    started.buy(SAND, quantity="0.05")
    assert sand() == ("0.35", "0", "0", "COMPRADO", True)
    extra = started.buy(SAND, quantity="0.001")
    assert sand() == ("0.351", "0", "0.001", "EXCESSO", True)
    assert _item(extra, SAND)["quantity_deviation"] == "0.001"
    assert extra["totals"]["over_count"] == 1 and extra["totals"]["done_count"] == 1


def test_values_are_stored_as_decimals(started: Api, db_session: Session) -> None:
    for _ in range(3):
        started.buy(CEMENT, quantity="0.1", unit_price="0.7")  # 0.07 each: 0.21, not 0.21000000000000002
    db_session.expire_all()
    entries = db_session.scalars(select(PurchaseEntry)).all()
    assert {type(v) for e in entries for v in (e.quantity, e.unit_price, e.total_paid)} == {Decimal}
    assert _item(started.call("GET"), CEMENT)["spent"] == "0.21"


def test_total_comes_from_the_unit_price_or_is_informed(started: Api) -> None:
    summary = started.buy(BLOCKS, quantity="333", unit_price="1.2345")
    entry = _item(summary, BLOCKS)["entries"][0]
    assert (entry["unit_price"], entry["total_paid"]) == ("1.2345", "411.09")  # 411.0885
    summary = started.buy(CEMENT, quantity="2", total_paid="79.9")
    entry = _item(summary, CEMENT)["entries"][0]
    assert (entry["unit_price"], entry["total_paid"]) == (None, "79.90")

    # Editing the quantity recalculates the total from the unit price
    entry = _item(summary, BLOCKS)["entries"][0]
    summary = started.call(
        "PUT", f"/entries/{entry['id']}", quantity="100", unit_price="1.5",
        purchased_on="2026-01-10", supplier="  Loja Exemplo ", note="  ",
    )
    changed = _item(summary, BLOCKS)["entries"][0]
    assert changed == {
        "id": entry["id"], "quantity": "100", "unit_price": "1.50", "total_paid": "150.00",
        "purchased_on": "2026-01-10", "supplier": "Loja Exemplo", "note": None,
    }


def test_buy_what_remains(started: Api) -> None:
    started.buy(BLOCKS, quantity="600")
    blocks = _item(started.buy(BLOCKS, buy_remaining=True, total_paid="30"), BLOCKS)
    assert [e["quantity"] for e in blocks["entries"]] == ["600", "25"]
    assert blocks["status"] == "COMPRADO"
    # A second tap, or another phone, does not buy it again
    assert started.buy(BLOCKS, 409, buy_remaining=True)["detail"] == "Não falta comprar nada deste material."


@pytest.mark.parametrize(
    ("material", "calculated", "budgeted", "packages"),
    [("paint", 5.8, "7.2", "2 galões de 3,6 L"), ("sealer", 2.9, "3.6", "1 galão de 3,6 L")],
)
def test_liquids_are_budgeted_by_the_closed_packages(
    api: Api, material: str, calculated: float, budgeted: str, packages: str
) -> None:
    """Buying exactly the suggested cans meets the budget instead of exceeding it."""
    api.change_room(0, length_m=29.0, painting_config={"enabled": True, "putty_type": "NENHUMA", "loss_pct": 0.0})
    key = f"pintura:{material}"
    shopping = api.client.get(f"{api.base}/shopping-list", headers=api.headers).json()
    listed = next(i for i in shopping["items"] if i["item_key"] == key)
    assert (listed["quantity"], listed["package_quantity"]) == (calculated, float(budgeted))

    item = _item(api.call("POST", "/start", code=201), key)
    assert (item["budgeted"], item["packaging_note"]) == (budgeted, packages)
    summary = api.buy(key, quantity=budgeted)
    item = _item(summary, key)
    assert (item["status"], item["excess"], item["remaining"]) == ("COMPRADO", "0", "0")
    assert summary["totals"]["over_count"] == 0 and not summary["diverged"]


def test_planned_price_and_deviations(started: Api) -> None:
    started.call("PATCH", f"/items/{BLOCKS}", planned_unit_price="1.20")  # 625 -> 750.00
    summary = started.call("PATCH", f"/items/{CEMENT}", planned_unit_price="40")  # 2 -> 80.00
    assert summary["totals"]["planned_total"] == "830.00"
    assert summary["totals"]["value_deviation"] is None  # nothing bought yet

    # A partial purchase is compared with the planned price of what was bought: 100 * (1.30 - 1.20)
    summary = started.buy(BLOCKS, quantity="100", unit_price="1.30")
    assert _item(summary, BLOCKS)["value_deviation"] == "10.00"
    # Complete, and 25 above the budget: 130 + 660 - 750
    summary = started.buy(BLOCKS, quantity="550", unit_price="1.20")
    blocks = _item(summary, BLOCKS)
    assert (blocks["quantity_deviation"], blocks["value_deviation"]) == ("25", "40.00")
    # Cheaper than planned
    summary = started.buy(CEMENT, quantity="2", total_paid="71.50")
    assert _item(summary, CEMENT)["value_deviation"] == "-8.50"
    # Bought without a planned price: spent, but outside the deviation
    summary = started.buy(FLOOR, quantity="3", total_paid="300")
    totals = summary["totals"]
    assert (totals["spent"], totals["planned_total"], totals["value_deviation"]) == ("1161.50", "830.00", "31.50")
    by_stage = {s["stage"]: s for s in summary["stages"]}
    assert (by_stage["ALVENARIA"]["spent"], by_stage["ALVENARIA"]["value_deviation"]) == ("861.50", "31.50")
    assert (by_stage["PISOS_AZULEJOS"]["spent"], by_stage["PISOS_AZULEJOS"]["planned_total"]) == ("300.00", None)

    # A purchase without a price makes the comparison of that item impossible
    summary = started.buy(CEMENT, quantity="1")
    assert _item(summary, CEMENT)["value_deviation"] is None
    assert summary["totals"]["unpriced_count"] == 1 and summary["totals"]["value_deviation"] == "40.00"

    summary = started.call("PATCH", f"/items/{BLOCKS}", planned_unit_price=None)
    assert _item(summary, BLOCKS)["planned_total"] is None


def test_manual_check_closes_an_item(started: Api) -> None:
    started.call("PATCH", f"/items/{CEMENT}", planned_unit_price="40")
    started.buy(CEMENT, quantity="1", total_paid="40")
    cement = _item(started.call("PATCH", f"/items/{CEMENT}", checked=True), CEMENT)
    # Nothing else will be bought: the other bag is a saving
    assert (cement["status"], cement["done"], cement["value_deviation"]) == ("CONFERIDO", True, "-40.00")
    assert (cement["remaining"], cement["planned_unit_price"]) == ("1", "40.00")
    cement = _item(started.call("PATCH", f"/items/{CEMENT}", checked=False), CEMENT)
    assert (cement["status"], cement["value_deviation"]) == ("PARCIAL", "0.00")


@pytest.mark.parametrize(
    "body",
    [
        {"quantity": "0"},
        {"quantity": "-1"},
        {"quantity": "1.0001"},
        {"quantity": "10000001"},
        {"quantity": "NaN"},
        {"quantity": "abc"},
        {},
        {"quantity": "1", "buy_remaining": True},
        {"quantity": "1", "unit_price": "-0.01"},
        {"quantity": "1", "unit_price": "1", "total_paid": "1"},
        {"quantity": "1", "total_paid": "1.001"},
        {"quantity": "10000", "unit_price": "100000"},
        {"quantity": "1", "supplier": "x" * 121},
        {"quantity": "1", "note": "x" * 256},
        {"quantity": "1", "purchased_on": (date.today() + timedelta(days=3)).isoformat()},
        {"quantity": "1", "purchased_on": "1999-12-31"},
    ],
)
def test_invalid_purchases_are_refused(started: Api, body: dict[str, Any]) -> None:
    started.buy(BLOCKS, 422, **body)
    assert _item(started.call("GET"), BLOCKS)["entries"] == []


def test_invalid_planned_price_is_refused(started: Api) -> None:
    for body in ({"planned_unit_price": "-1"}, {"planned_unit_price": "100001"}, {"checked": None}):
        started.call("PATCH", f"/items/{BLOCKS}", code=422, **body)


# --- Permissions, deletion, duplication and audit -------------------------------------------


def _requests(entry_id: str) -> list[tuple[str, str, dict[str, Any] | None]]:
    return [
        ("GET", "", None),
        ("POST", "/start", None),
        ("POST", "/refresh", None),
        ("PATCH", f"/items/{BLOCKS}", {"checked": True}),
        ("POST", "/entries", {"item_key": BLOCKS, "quantity": "1"}),
        ("PUT", f"/entries/{entry_id}", {"quantity": "1"}),
        ("DELETE", f"/entries/{entry_id}", None),
    ]


def test_permissions(started: Api, db_session: Session) -> None:
    entry = _item(started.buy(BLOCKS, quantity="5"), BLOCKS)["entries"][0]["id"]
    db_session.add(
        User(email="bia@example.com", full_name="Bia", hashed_password=hash_password("ComumPass123!"), role="user")
    )
    db_session.commit()
    client = started.client
    login = client.post("/api/auth/login", json={"email": "bia@example.com", "password": "ComumPass123!"})
    other = {"Authorization": f"Bearer {login.json()['access_token']}"}
    client.cookies.clear()
    for method, path, body in _requests(entry):
        def status(url: str, headers: dict[str, str] | None) -> int:
            return client.request(method, url + path, headers=headers, json=body).status_code  # noqa: B023

        assert status(started.url, None) == 401, path
        assert status(started.url, other) == 403, path
        assert status("/api/projects/nao-existe/purchases", started.headers) == 404, path
    assert [e["quantity"] for e in _item(started.call("GET"), BLOCKS)["entries"]] == ["5"]


def test_unknown_material_or_purchase_is_404(started: Api) -> None:
    started.buy("alvenaria:nao-existe", 404, quantity="1")
    started.call("PATCH", "/items/alvenaria:nao-existe", code=404, checked=True)
    started.call("PUT", "/entries/nao-existe", code=404, quantity="1")
    started.call("DELETE", "/entries/nao-existe", code=404)


def test_purchase_of_another_project_is_404(started: Api) -> None:
    entry = _item(started.buy(BLOCKS, quantity="5"), BLOCKS)["entries"][0]["id"]
    copy = started.client.post(f"{started.base}/duplicate", headers=started.headers).json()
    other = Api(started.client, started.headers, copy)
    other.call("POST", "/start", code=201)
    other.call("DELETE", f"/entries/{entry}", code=404)
    other.call("PUT", f"/entries/{entry}", code=404, quantity="1")


def _count(db: Session) -> list[int]:
    return [db.scalar(select(func.count()).select_from(t)) or 0 for t in (PurchasePlan, PurchaseItem, PurchaseEntry)]


def test_deleting_the_project_deletes_its_purchases(started: Api, db_session: Session) -> None:
    started.buy(BLOCKS, quantity="5")
    assert _count(db_session) == [1, 7, 1]
    assert started.client.delete(started.base, headers=started.headers).status_code == 204
    assert _count(db_session) == [0, 0, 0]


def test_duplicate_starts_without_purchases(started: Api, db_session: Session) -> None:
    started.buy(BLOCKS, quantity="5", total_paid="10")
    before = _count(db_session)
    copy = started.client.post(f"{started.base}/duplicate", headers=started.headers).json()
    assert _count(db_session) == before
    other = Api(started.client, started.headers, copy)
    assert other.call("GET")["started_at"] is None
    assert other.call("POST", "/start", code=201)["totals"]["spent"] == "0.00"
    assert started.call("GET")["totals"]["spent"] == "10.00"


def test_changes_are_audited(started: Api, db_session: Session) -> None:
    entry = _item(started.buy(BLOCKS, quantity="5", supplier="Loja Exemplo"), BLOCKS)["entries"][0]["id"]
    started.call("PUT", f"/entries/{entry}", quantity="6")
    started.call("DELETE", f"/entries/{entry}")
    started.call("POST", "/refresh")
    started.buy(BLOCKS, 422, quantity="0")
    audit_store.drain()
    events = db_session.scalars(
        select(AuditEvent).where(AuditEvent.event_type.like("purchase%")).order_by(AuditEvent.id)
    ).all()
    details = {"item": BLOCKS, "purchase": entry}
    assert [(e.event_type, e.details) for e in events] == [
        ("purchase_plan_started", {"items": 7}),
        ("purchase_created", details),
        ("purchase_updated", details),
        ("purchase_deleted", details),
        ("purchase_plan_updated", {"items": 7}),
    ]
    assert {(e.resource_type, e.resource_id, e.resource_label, e.status) for e in events} == {
        ("project", started.project["id"], "Casa", "success")
    }
