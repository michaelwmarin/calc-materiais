"""Side by side comparison of two scenarios: the figures of the shopping list, and nothing saved."""

from copy import deepcopy
import hashlib
import json
from typing import Any

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.audit_store import audit_store
from app.models.project import Project
from app.models.room import Room
from app.schemas.comparison import ComparisonResponse
from app.schemas.room import RoomCreate
from app.services.aggregator import build_shopping_list
from app.services.comparison import compare_rooms
from app.services.rooms import room_from_payload
from app.services.templates import PROJECT_TEMPLATES, ROOM_TEMPLATES

TABLES = (
    "projects", "rooms", "project_elements", "purchase_plans", "purchase_items", "purchase_entries", "audit_events",
)
TEMPLATE_ROOMS = [t["room"] for t in ROOM_TEMPLATES.values()] + [
    room for t in PROJECT_TEMPLATES.values() for room in t["rooms"]
]


def _room(**configs: Any) -> dict[str, Any]:
    return {"name": "Quarto", "width_m": 3.0, "length_m": 4.0, "ceiling_height_m": 2.5, **configs}


def _compare(a: dict[str, Any], b: dict[str, Any], loss: float | None = None) -> ComparisonResponse:
    return compare_rooms(RoomCreate(**a), RoomCreate(**b), loss)


def _masonry(block: str, **changes: Any) -> dict[str, Any]:
    return _room(masonry_config={"enabled": True, "block_type": block, **changes})


def _paint(**changes: Any) -> dict[str, Any]:
    return _room(painting_config={"enabled": True, "include_sealer": False, "putty_type": "NENHUMA", **changes})


def _tiles(**changes: Any) -> dict[str, Any]:
    return _room(tiling_config={"enabled": True, **changes})


@pytest.mark.parametrize("loss", [None, 0.0, 20.0])
@pytest.mark.parametrize("template", TEMPLATE_ROOMS, ids=lambda room: room.get("name", ""))
def test_a_room_compared_with_itself_matches_its_shopping_list(template: dict[str, Any], loss: float | None) -> None:
    room = {**deepcopy(template), "name": "Modelo"}
    result = _compare(room, room, loss)
    project = Project(id="p", name="Obra")
    expected = build_shopping_list(project, [Room(**room_from_payload(RoomCreate(**room)))], loss)
    assert expected.items
    assert [(r.a.item_key, r.a.quantity, r.a.unit, r.a.packaging_note) for r in result.rows if r.a] == [
        (i.item_key, i.quantity, i.unit, i.packaging_note) for i in expected.items
    ]
    for row in result.rows:
        assert row.a == row.b and row.same_product and (row.difference, row.difference_pct) == (0, 0)
    assert all(stage.changed == 0 for stage in result.stages)
    assert result.a == result.b and result.a.item_count == len(expected.items)
    assert "da obra" not in result.model_dump_json()  # a single room: no text about the whole project


def test_ceramic_and_concrete_blocks() -> None:
    result = _compare(_masonry("CERAMICO_14x19x19"), _masonry("CONCRETO_14x19x39"))
    blocks = result.rows[0]
    assert blocks.a and blocks.b
    assert (blocks.a.item_key, blocks.b.item_key) == (
        "alvenaria:blocks:ceramico-14x19x19", "alvenaria:blocks:concreto-14x19x39",
    )
    assert blocks.key == "alvenaria:blocks" and not blocks.same_product
    # 35 m² of walls, 25 and 12.5 blocks per m², 10% of loss
    assert (blocks.a.quantity, blocks.b.quantity) == (963, 482)
    assert (blocks.difference, blocks.difference_pct) == (-481, -49.9)
    assert blocks.a.quantity_text == "963 un" and blocks.a.packages[0].unit == "un"
    # The mortar is the same product, in another quantity
    assert [(r.key, r.same_product) for r in result.rows[1:]] == [
        ("alvenaria:masonry-cement", True), ("alvenaria:masonry-sand", True),
    ]
    assert result.stages[0].model_dump() == {
        "stage": "ALVENARIA", "label": "Alvenaria", "items_a": 3, "items_b": 3, "changed": 2,
    }  # the cement rounds up to the same bags


def test_items_of_a_single_scenario() -> None:
    result = _compare(_masonry("CERAMICO_9x19x19"), _masonry("CERAMICO_9x19x19", mortar_mix="1:2:8"))
    lime = next(row for row in result.rows if row.key == "alvenaria:masonry-lime")
    assert lime.a is None and lime.b and (lime.difference, lime.difference_pct) == (None, None)
    reverse = _compare(_masonry("CERAMICO_9x19x19", mortar_mix="1:2:8"), _room())
    assert reverse.rows and all(row.b is None for row in reverse.rows)
    assert (reverse.stages[0].items_a, reverse.stages[0].items_b) == (4, 0)


def test_paint_with_another_yield_is_another_product() -> None:
    result = _compare(_paint(paint_yield_m2_per_l=8, coats=3), _paint(paint_yield_m2_per_l=12, coats=2))
    (paint,) = result.rows
    assert paint.a and paint.b and not paint.same_product
    # 47 m² of walls and ceiling: x 3 / 8 and x 2 / 12, with 5% of loss
    assert (paint.a.quantity, paint.b.quantity) == (18.5, 8.2)
    assert (paint.difference, paint.difference_pct) == (-10.3, -55.7)
    assert [(p.unit, p.quantity) for p in paint.a.packages] == [("lata de 18 L", 1), ("galão de 3,6 L", 1)]
    assert [(p.unit, p.quantity) for p in paint.b.packages] == [("galão de 3,6 L", 3)]
    # Only the coats: the same paint
    assert _compare(_paint(coats=3), _paint(coats=2)).rows[0].same_product


def test_straight_and_diagonal_tiles_are_the_same_product() -> None:
    result = _compare(_tiles(laying_pattern="RETO"), _tiles(laying_pattern="DIAGONAL"))
    tiles = result.rows[0]
    assert tiles.a and tiles.b and tiles.key == "pisos-azulejos:tiles:floor" and tiles.same_product
    # 12 m² in boxes of 2 m²: 13.2 and 13.8 m² with the usual 10% and 15%
    assert (tiles.a.quantity_text, tiles.b.quantity_text, tiles.difference) == ("7 caixas", "7 caixas", 0)
    other_box = _compare(_tiles(), _tiles(laying_pattern="DIAGONAL", box_area_m2=1.5)).rows[0]
    assert not other_box.same_product and other_box.difference == 3
    one = _compare(_tiles(box_area_m2=20), _tiles(box_area_m2=20)).rows[0]
    assert one.a and one.a.quantity_text == "1 caixa" and one.a.packages[0].unit == "caixa"


def test_floor_and_wall_tiles_are_not_mixed() -> None:
    walls = {"wall_enabled": True, "floor_enabled": False, "laying_pattern": "DIAGONAL"}
    rows = [r for r in _compare(_tiles(), _tiles(**walls)).rows if "tiles" in r.key]
    assert [(bool(r.a), bool(r.b)) for r in rows] == [(True, False), (False, True)]


def test_other_waterproofing_system_and_package() -> None:
    def proofing(**changes: Any) -> dict[str, Any]:
        return _room(extras_config={"waterproofing": {"enabled": True, **changes}})

    systems = _compare(proofing(), proofing(system="MANTA_ASFALTICA"))
    assert sorted((bool(r.a), bool(r.b)) for r in systems.rows) == [(False, True), (False, True), (True, False)]
    # 18 and 20 kg boxes: side by side, but a difference in boxes would mislead
    boxes = _compare(proofing(), proofing(polymer={"package_kg": 20})).rows[0]
    assert boxes.a and boxes.b and boxes.difference is None and not boxes.same_product


def test_reinforcement_mesh_in_a_single_scenario() -> None:
    def room(**changes: Any) -> dict[str, Any]:
        return _room(extras_config={"waterproofing": {"enabled": True, **changes}})

    result = _compare(room(), room(reinforcement_enabled=True))
    [row] = [r for r in result.rows if r.a is None]
    assert row.b and row.b.material == "Tela de reforço (poliéster/véu)"


def test_global_loss_and_cement_note() -> None:
    both = {**_masonry("CERAMICO_9x19x19"), "plaster_config": {"enabled": True}}
    result = _compare(both, _masonry("CERAMICO_9x19x19"), 0.0)
    assert result.loss_override_pct == 0 and result.rows[0].a and result.rows[0].a.quantity == 875
    assert result.a.cement_note and result.a.cement_note.startswith("Cimento do cenário (alvenaria + ")
    assert result.b.cement_note is None
    assert [s.stage for s in result.stages] == ["ALVENARIA", "REVESTIMENTO_BASE"]


# --- Route ---


@pytest.fixture()
def project_id(client: TestClient, admin_headers: dict[str, str]) -> str:
    created = client.post("/api/projects", headers=admin_headers, json={"name": "Obra", "usage_type": "REFORMA"})
    return created.json()["id"]


BODY = {"a": _masonry("CERAMICO_14x19x19"), "b": _masonry("CONCRETO_14x19x39")}


def _fingerprint(db: Session) -> dict[str, tuple[int, str]]:
    audit_store.drain()
    result = {}
    for table in TABLES:
        rows = [str(tuple(row)) for row in db.execute(text(f"select * from {table} order by 1"))]
        result[table] = (len(rows), hashlib.sha256("\n".join(rows).encode()).hexdigest())
    return result


def test_nothing_is_saved_or_audited(
    client: TestClient, admin_headers: dict[str, str], project_id: str, db_session: Session
) -> None:
    url = f"/api/projects/{project_id}"
    saved = client.post(f"{url}/rooms", headers=admin_headers, json=BODY["a"]).json()
    client.post(f"{url}/purchases/start", headers=admin_headers)
    csv = client.get(f"{url}/export/csv", headers=admin_headers).content
    before = _fingerprint(db_session)
    assert before["rooms"][0] == before["purchase_plans"][0] == 1 and before["audit_events"][0] > 0
    for _ in range(3):
        response = client.post(f"{url}/compare", headers=admin_headers, json=BODY)
        assert response.status_code == 200
    assert _fingerprint(db_session) == before
    assert not db_session.new and not db_session.dirty
    # The saved room and its list are the same as scenario A
    listed = client.get(f"{url}/shopping-list", headers=admin_headers).json()
    assert [r["a"]["quantity"] for r in response.json()["rows"]] == [i["quantity"] for i in listed["items"]]
    assert client.get(url, headers=admin_headers).json()["rooms"] == [saved]
    after = client.get(f"{url}/export/csv", headers=admin_headers).content

    def table(content: bytes) -> list[str]:
        lines = content.decode("utf-8-sig").splitlines()
        return lines[next(i for i, line in enumerate(lines) if line.startswith("Categoria;")) :]

    assert table(after) == table(csv) and len(table(after)[0].split(";")) == 6


def test_only_the_owner_compares(client: TestClient, admin_headers: dict[str, str], project_id: str) -> None:
    url = f"/api/projects/{project_id}/compare"
    client.cookies.clear()
    assert client.post(url, json=BODY).status_code == 401
    other = {"email": "outra@example.com", "full_name": "Outra Pessoa", "password": "OutraSenha123!", "role": "user"}
    assert client.post("/api/users", headers=admin_headers, json=other).status_code == 201
    login = client.post("/api/auth/login", json={"email": other["email"], "password": other["password"]})
    client.cookies.clear()
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    assert client.post(url, headers=headers, json=BODY).status_code == 403
    assert client.post("/api/projects/nao-existe/compare", headers=headers, json=BODY).status_code == 404
    # No room is read from the database, so there is no way to point to one of another project
    refused = client.post(url, headers=admin_headers, json={**BODY, "room_id": "x"})
    assert refused.status_code == 422


def test_another_site_is_refused(client: TestClient, admin_headers: dict[str, str], project_id: str) -> None:
    headers = {**admin_headers, "Origin": "https://outro-site.example"}
    assert client.post(f"/api/projects/{project_id}/compare", headers=headers, json=BODY).status_code == 403


@pytest.mark.parametrize(
    "changes",
    [
        {"b": None},
        {"b": {**BODY["b"], "length_m": 0}},
        {"b": {**BODY["b"], "width_m": 501}},
        {"b": _masonry("DRYWALL")},
        {"b": _masonry("CERAMICO_9x19x19", loss_pct=51)},
        {"a": _paint(paint_yield_m2_per_l=0)},
        {"a": _paint(coats=7)},
        {"a": _tiles(box_area_m2=0)},
        {"loss_override_pct": 51},
        {"loss_override_pct": -1},
        {"save": True},
    ],
    ids=json.dumps,
)
def test_invalid_scenarios(
    client: TestClient, admin_headers: dict[str, str], project_id: str, changes: dict[str, Any]
) -> None:
    response = client.post(f"/api/projects/{project_id}/compare", headers=admin_headers, json={**BODY, **changes})
    assert response.status_code == 422
