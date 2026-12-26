"""Tests for project duplication and the room template catalog."""

import re
from typing import Any

from fastapi.testclient import TestClient
import pytest
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.room import Room
from app.models.user import User
from app.services.templates import ROOM_TEMPLATES

PASSWORD = "SenhaForte123!"
ROOM_CONFIGS = ("masonry_config", "plaster_config", "tiling_config", "painting_config", "extras_config")
ROOM_FIELDS = (
    "name", "surface_type", "width_m", "length_m", "ceiling_height_m", "openings_area_m2", *ROOM_CONFIGS,
)


def _copied_fields(project: dict[str, Any]) -> list[dict[str, Any]]:
    return [{field: room[field] for field in ROOM_FIELDS} for room in project["rooms"]]


@pytest.fixture()
def project(client: TestClient, admin_headers: dict[str, str]) -> dict[str, Any]:
    """Project with every module, a different loss in each room and one room without configs."""
    created = client.post(
        "/api/projects",
        headers=admin_headers,
        json={
            "name": "Casa Exemplo", "usage_type": "COMERCIAL", "notes": "Fase 1",
            "technical_responsible": "Eng. Exemplo", "art_rrt_number": "ART-1",
            "permit_number": "ALV-1", "address": "Rua A, 10",
        },
    ).json()
    url = f"/api/projects/{created['id']}"
    rooms: list[dict[str, Any]] = [
        {
            "name": "Suíte", "width_m": 3.3, "length_m": 4.1, "openings_area_m2": 3.1,
            "masonry_config": {"enabled": True, "block_type": "TIJOLO_MACICO", "loss_pct": 12.5},
            "painting_config": {"enabled": True, "coats": 3, "loss_pct": 7.0},
            "extras_config": {
                "openings": [{"kind": "porta", "width_m": 0.8, "height_m": 2.1}],
                "finishes": {"enabled": True},
            },
        },
        {
            "name": "Banheiro", "width_m": 1.6, "length_m": 2.4,
            "plaster_config": {"enabled": True, "contrapiso": {"enabled": True, "thickness_mm": 35}},
            "tiling_config": {
                "enabled": True, "wall_enabled": True, "wall_tile_height_m": 1.5, "box_area_m2": 2.2,
                "wall_box_area_m2": 1.5, "floor_reserve_boxes": 1, "wall_reserve_boxes": 2,
            },
        },
        {"name": "Muro", "surface_type": "MURO", "width_m": 0.14, "length_m": 12.0},
        {"name": "Área externa", "length_m": 5.0},
    ]
    for room in rooms:
        assert client.post(f"{url}/rooms", headers=admin_headers, json=room).status_code == 201
    return client.get(url, headers=admin_headers).json()


def _duplicate(client: TestClient, project_id: str, headers: dict[str, str]) -> dict[str, Any]:
    resp = client.post(f"/api/projects/{project_id}/duplicate", headers=headers)
    assert resp.status_code == 201
    return resp.json()


def test_duplicate_copies_rooms_and_clears_official_numbers(
    client: TestClient, db_session: Session, admin_headers: dict[str, str], project: dict[str, Any]
) -> None:
    copy = _duplicate(client, project["id"], admin_headers)

    assert copy["name"] == "Casa Exemplo (Cópia)"
    assert copy["art_rrt_number"] is None
    assert copy["permit_number"] is None
    for field in ("usage_type", "notes", "technical_responsible", "address"):
        assert copy[field] == project[field]
    assert copy["room_count"] == 4
    assert _copied_fields(copy) == _copied_fields(project)  # same content, in the same order
    assert not {r["id"] for r in copy["rooms"]} & {r["id"] for r in project["rooms"]}

    # The stored JSON is the same, not just what the API makes of it
    for original, copied in zip(project["rooms"], copy["rooms"], strict=True):
        before, after = db_session.get(Room, original["id"]), db_session.get(Room, copied["id"])
        assert before is not None and after is not None
        for field in ROOM_CONFIGS:
            assert getattr(after, field) == getattr(before, field)

    def quantities(project_id: str) -> list[tuple[str, float]]:
        resp = client.get(f"/api/projects/{project_id}/shopping-list", headers=admin_headers)
        return [(i["material"], i["quantity"]) for i in resp.json()["items"]]

    assert quantities(copy["id"]) == quantities(project["id"]) != []
    listed = client.get("/api/projects", headers=admin_headers).json()
    assert [p["name"] for p in listed] == ["Casa Exemplo (Cópia)", "Casa Exemplo"]


def test_duplicate_keeps_tile_boxes_and_reserve(
    client: TestClient, admin_headers: dict[str, str], project: dict[str, Any]
) -> None:
    copy = _duplicate(client, project["id"], admin_headers)
    tiling = copy["rooms"][1]["tiling_config"]
    assert (tiling["box_area_m2"], tiling["wall_box_area_m2"]) == (2.2, 1.5)
    assert (tiling["floor_reserve_boxes"], tiling["wall_reserve_boxes"]) == (1, 2)


def test_api_refuses_an_invalid_reserve(
    client: TestClient, admin_headers: dict[str, str], project: dict[str, Any]
) -> None:
    url = f"/api/projects/{project['id']}/rooms/{project['rooms'][1]['id']}"
    for reserve in (-1, 1.5):
        body = {"tiling_config": {"enabled": True, "floor_reserve_boxes": reserve}}
        assert client.put(url, headers=admin_headers, json=body).status_code == 422


def test_changing_the_copy_keeps_the_original(
    client: TestClient, admin_headers: dict[str, str], project: dict[str, Any]
) -> None:
    copy = _duplicate(client, project["id"], admin_headers)
    url = f"/api/projects/{copy['id']}"
    room_url = f"{url}/rooms/{copy['rooms'][0]['id']}"
    edited = client.put(
        room_url, headers=admin_headers,
        json={"name": "Outro", "masonry_config": {"enabled": True, "loss_pct": 40.0}},
    )
    assert edited.status_code == 200
    assert client.put(url, headers=admin_headers, json={"name": "Outra obra"}).status_code == 200

    original_url = f"/api/projects/{project['id']}"
    assert client.get(original_url, headers=admin_headers).json() == project
    other = _duplicate(client, project["id"], admin_headers)
    other_room = f"/api/projects/{other['id']}/rooms/{other['rooms'][0]['id']}"
    assert client.delete(other_room, headers=admin_headers).status_code == 204
    assert client.delete(url, headers=admin_headers).status_code == 204
    assert client.get(original_url, headers=admin_headers).json() == project


def test_duplicate_name_fits_the_column(client: TestClient, admin_headers: dict[str, str]) -> None:
    long_name = "Residencial " + "x" * 168
    assert len(long_name) == 180
    created = client.post("/api/projects", headers=admin_headers, json={"name": long_name}).json()
    copy = _duplicate(client, created["id"], admin_headers)
    assert copy["name"] == long_name[:172] + " (Cópia)"
    assert len(copy["name"]) == 180
    assert copy["rooms"] == []


def test_only_the_owner_or_an_admin_can_duplicate(
    client: TestClient, db_session: Session, admin_headers: dict[str, str], project: dict[str, Any]
) -> None:
    db_session.add(User(email="ana@example.com", full_name="Ana", hashed_password=hash_password(PASSWORD)))
    db_session.commit()
    login = client.post("/api/auth/login", json={"email": "ana@example.com", "password": PASSWORD})
    ana = {"Authorization": f"Bearer {login.json()['access_token']}"}
    client.cookies.clear()

    url = f"/api/projects/{project['id']}/duplicate"
    assert client.post(url).status_code == 401
    assert client.post(url, headers=ana).status_code == 403
    assert client.post("/api/projects/inexistente/duplicate", headers=ana).status_code == 404
    assert client.get("/api/projects", headers=ana).json() == []
    assert len(client.get("/api/projects", headers=admin_headers).json()) == 1

    # An admin may copy a user's project, and the copy stays with the admin
    owned = client.post("/api/projects", headers=ana, json={"name": "Obra da Ana"}).json()
    _duplicate(client, owned["id"], admin_headers)
    assert [p["name"] for p in client.get("/api/projects", headers=ana).json()] == ["Obra da Ana"]
    assert len(client.get("/api/projects", headers=admin_headers).json()) == 2


def test_room_templates_require_a_session(client: TestClient) -> None:
    assert client.get("/api/templates/rooms").status_code == 401


def test_room_template_catalog(client: TestClient, admin_headers: dict[str, str]) -> None:
    catalog = client.get("/api/templates/rooms", headers=admin_headers).json()
    assert [t["name"] for t in catalog] == [
        "Banheiro padrão", "Quarto 3×3", "Cozinha", "Sala", "Área de serviço / Lavanderia",
    ]
    wet = ["Revestimento de Base", "Pisos e Azulejos", "Pintura"]
    assert [t["modules"] for t in catalog] == [wet, wet[1:], wet, wet[1:], wet]
    # Reading the catalog saves nothing
    assert client.get("/api/projects", headers=admin_headers).json() == []


@pytest.mark.parametrize("slug", ROOM_TEMPLATES)
def test_room_template_creates_a_valid_room(
    client: TestClient, admin_headers: dict[str, str], slug: str
) -> None:
    catalog = client.get("/api/templates/rooms", headers=admin_headers).json()
    template = next(t for t in catalog if t["slug"] == slug)
    project = client.post("/api/projects", headers=admin_headers, json={"name": "Obra"}).json()
    url = f"/api/projects/{project['id']}"
    resp = client.post(f"{url}/rooms", headers=admin_headers, json=template["room"])
    assert resp.status_code == 201
    room = resp.json()
    geometry = room["calculation"]["geometry"]
    assert geometry["net_wall_area_m2"] > 0 and geometry["floor_area_m2"] > 0

    shopping = client.get(f"{url}/shopping-list", headers=admin_headers).json()
    assert [c["category"] for c in shopping["categories"]] == template["modules"]
    assert all(item["quantity"] > 0 for item in shopping["items"])

    # Openings match the sizes in the description ("Porta e passagem" are two openings)
    sizes = re.findall(r"(\d,\d\d) × (\d,\d\d) m", template["description"])
    areas = [float(w.replace(",", ".")) * float(h.replace(",", ".")) for w, h in sizes]
    if "passagem" in template["description"]:
        areas.append(areas[0])
    assert room["openings_area_m2"] == pytest.approx(sum(areas), abs=0.005)
    # What the form cannot show must not come preset, and tiled walls are not painted
    assert room["tiling_config"]["wall_tile_height_m"] is None
    assert room["painting_config"]["include_walls"] is not room["tiling_config"]["wall_enabled"]
