"""Openings listed in the templates: same area as before, realistic measures and no other module turned on."""

from typing import Any

from fastapi.testclient import TestClient
import pytest

from app.services.calculator import calculate_room
from app.services.rooms import ROOM_FIELDS
from app.services.templates import PROJECT_TEMPLATES, ROOM_TEMPLATES

ROOMS: dict[str, dict[str, Any]] = {
    **{f"cômodo: {slug}": tpl["room"] for slug, tpl in ROOM_TEMPLATES.items()},
    **{f"{slug}: {room['name']}": room for slug, tpl in PROJECT_TEMPLATES.items() for room in tpl["rooms"]},
}
# The hallway has no usual set of doors with its area, and the wall has no openings
WITHOUT_LIST = {
    "pintura-apartamento-2-quartos: Circulação / Corredor",
    "construcao-muro-20m: Muro de Divisa 20m",
}
LISTED = {key: room for key, room in ROOMS.items() if key not in WITHOUT_LIST}

# Taken from the walls before the lists existed
AREAS = {
    "cômodo: banheiro-padrao": 1.83,
    "cômodo: quarto-3x3": 3.12,
    "cômodo: cozinha": 2.88,
    "cômodo: sala": 6.18,
    "cômodo: area-de-servico": 2.28,
    "reforma-banheiro: Banheiro Social": 2.1,
    "pintura-apartamento-2-quartos: Sala de Estar e Jantar": 6.5,
    "pintura-apartamento-2-quartos: Quarto Casal": 3.8,
    "pintura-apartamento-2-quartos: Quarto Solteiro": 3.2,
    "pintura-apartamento-2-quartos: Circulação / Corredor": 4.8,
    "construcao-muro-20m: Muro de Divisa 20m": 0.0,
}


def _calculate(room: dict[str, Any], loss: float | None = None):
    values = {field: room[field] for field in ROOM_FIELDS if field in room and field != "name"}
    return calculate_room(**values, loss_override_pct=loss)


def test_every_template_keeps_its_area_and_only_the_exceptions_have_no_list() -> None:
    assert {key: room["openings_area_m2"] for key, room in ROOMS.items()} == AREAS
    assert {key for key, room in ROOMS.items() if "extras_config" not in room} == WITHOUT_LIST


@pytest.mark.parametrize("key", LISTED)
def test_the_list_changes_no_figure(key: str) -> None:
    room = LISTED[key]
    before = {field: value for field, value in room.items() if field != "extras_config"}
    for loss in (None, 0.0, 17.0):
        assert _calculate(room, loss) == _calculate(before, loss)
    result = _calculate(room)
    # In use, and not added to the manual figure
    assert result.geometry.openings_area_m2 == AREAS[key]
    assert (result.finishes, result.waterproofing, result.drywall_ceiling) == (None, None, None)


@pytest.mark.parametrize("key", LISTED)
def test_the_openings_fit_the_walls(key: str) -> None:
    room = LISTED[key]
    extras = room["extras_config"]
    assert set(extras) == {"openings", "openings_source"} and extras["openings_source"] == "LISTA"
    openings = extras["openings"]
    assert any(o["kind"] == "porta" for o in openings)
    for opening in openings:
        assert opening["width_m"] <= min(room["width_m"], room["length_m"])
        assert opening["height_m"] < room["ceiling_height_m"]
        assert opening["kind"] == "janela" or (0.7 <= opening["width_m"] <= 0.9 and opening["height_m"] == 2.1)


def test_a_room_template_reaches_the_form_with_its_openings(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    templates = {t["slug"]: t for t in client.get("/api/templates/rooms", headers=admin_headers).json()}
    room = templates["sala"]["room"]
    assert [(o["kind"], o["label"]) for o in room["extras_config"]["openings"]] == [
        ("porta", ""), ("porta", "Passagem"), ("janela", ""),
    ]
    assert "Rodapés, Soleiras e Peitoris" not in templates["sala"]["modules"]

    project = client.post("/api/projects", headers=admin_headers, json={"name": "Obra", "usage_type": "REFORMA"})
    url = f"/api/projects/{project.json()['id']}/rooms"
    saved = client.post(url, headers=admin_headers, json=room).json()
    assert saved["calculation"]["geometry"]["openings_area_m2"] == 6.18
    assert saved["extras_config"]["finishes"]["enabled"] is False


def test_clones_do_not_share_the_openings(client: TestClient, admin_headers: dict[str, str]) -> None:
    url = "/api/templates/reforma-banheiro/clone"
    room = client.post(url, headers=admin_headers).json()["rooms"][0]
    assert room["calculation"]["geometry"]["openings_area_m2"] == 2.1
    path = f"/api/projects/{room['project_id']}/rooms/{room['id']}"
    changed = client.put(path, headers=admin_headers, json={"extras_config": {"openings": []}}).json()
    assert changed["extras_config"]["openings"] == []
    again = client.post(url, headers=admin_headers).json()["rooms"][0]
    assert len(again["extras_config"]["openings"]) == 2
