"""Wall and distance of the openings, and how the doors open: optional, checked when saved and with no effect on any figure."""

from copy import deepcopy
from typing import Any

from fastapi.testclient import TestClient
import pytest

from app.services.templates import PROJECT_TEMPLATES, ROOM_TEMPLATES

DOOR = {"kind": "porta", "width_m": 0.8, "height_m": 2.1}
WINDOW = {"kind": "janela", "width_m": 1.2, "height_m": 1.2}
SIZE = {"width_m": 3.0, "length_m": 4.0, "ceiling_height_m": 2.7, "openings_area_m2": 1.0}
MODULES = {
    "masonry_config": {"enabled": True}, "plaster_config": {"enabled": True}, "tiling_config": {"enabled": True},
    "painting_config": {"enabled": True},
}


@pytest.fixture()
def url(client: TestClient, admin_headers: dict[str, str]) -> str:
    project = client.post("/api/projects", headers=admin_headers, json={"name": "Obra", "usage_type": "REFORMA"})
    return f"/api/projects/{project.json()['id']}"


def _room(*openings: dict[str, Any], **changes: Any) -> dict[str, Any]:
    extras = {
        "openings": list(openings),
        "finishes": {"enabled": True, "threshold": {"enabled": True}, "sill": {"enabled": True}},
        "waterproofing": {"enabled": True},
        "drywall_ceiling": {"enabled": True},
    }
    return {"name": "Sala", **SIZE, **MODULES, "extras_config": extras, **changes}


@pytest.mark.parametrize("position", [{}, {"wall": None, "offset_m": None}])
def test_the_position_is_optional(
    client: TestClient, admin_headers: dict[str, str], url: str, position: dict[str, Any]
) -> None:
    saved = client.post(f"{url}/rooms", headers=admin_headers, json=_room({**DOOR, **position}))
    assert saved.status_code == 201
    opening = saved.json()["extras_config"]["openings"][0]
    assert (opening["wall"], opening["offset_m"]) == (None, None)


@pytest.mark.parametrize(
    ("opening", "changes"),
    [
        ({**DOOR, "wall": "SUPERIOR", "offset_m": 0}, {}),
        ({**DOOR, "wall": "INFERIOR", "offset_m": 2.2}, {}),  # ends exactly at the corner, 3.0000000000000004
        ({**DOOR, "wall": "ESQUERDA", "offset_m": 3.2}, {}),  # along the length, not the width
        ({**DOOR, "wall": "DIREITA"}, {}),
        ({**WINDOW, "wall": "DIREITA", "quantity": 3}, {}),
        ({**DOOR, "wall": "FRONTAL", "offset_m": 19.2}, {"surface_type": "MURO", "length_m": 20.0}),
        ({**DOOR, "door_type": "CORRER", "door_side": "FIM", "door_swing": "FORA"}, {}),
        ({**DOOR, "width_m": 1.6, "door_type": "ABRIR_DUPLA", "door_swing": "FORA", "quantity": 2}, {}),
        # Longer than any wall, as it was already accepted: without a wall there is nothing to check
        ({**DOOR, "width_m": 9.0}, {}),
    ],
)
def test_valid_positions_are_kept(
    client: TestClient, admin_headers: dict[str, str], url: str, opening: dict[str, Any], changes: dict[str, Any]
) -> None:
    saved = client.post(f"{url}/rooms", headers=admin_headers, json=_room(opening, **changes))
    assert saved.status_code == 201, saved.text
    room = client.get(url, headers=admin_headers).json()["rooms"][0]
    kept = room["extras_config"]["openings"][0]
    for field in ("wall", "offset_m", "door_type", "door_side", "door_swing"):
        assert kept[field] == opening.get(field)
    # Copied along with the project
    copy = client.post(f"{url}/duplicate", headers=admin_headers).json()
    assert copy["rooms"][0]["extras_config"] == room["extras_config"]


INVALID = [
    ({**DOOR, "offset_m": 0.5}, {}, "Escolha a parede"),
    ({**DOOR, "wall": "SUPERIOR", "offset_m": 0.5, "quantity": 2}, {}, "quantidade 1"),
    ({**DOOR, "wall": "SUPERIOR", "offset_m": 2.21}, {}, "Porta 1: a distância mais a largura passam"),
    ({**DOOR, "wall": "DIREITA", "offset_m": 3.21}, {}, "parede direita"),
    ({**WINDOW, "wall": "INFERIOR", "quantity": 3}, {}, "parede inferior"),
    ({**DOOR, "wall": "FRONTAL"}, {}, "só de muro"),
    ({**DOOR, "wall": "SUPERIOR"}, {"surface_type": "MURO"}, "só tem a parede frontal"),
    ({**DOOR, "wall": "FRONTAL", "offset_m": 3.5}, {"surface_type": "MURO"}, "parede frontal"),
    ({**DOOR, "wall": "NORTE"}, {}, "SUPERIOR"),
    ({**DOOR, "wall": "SUPERIOR", "offset_m": -0.1}, {}, "greater than or equal"),
    ({**DOOR, "door_type": "PIVOTANTE"}, {}, "ABRIR_DUPLA"),
    ({**WINDOW, "door_type": "CORRER"}, {}, "só para portas"),
    ({**WINDOW, "door_swing": "FORA"}, {}, "só para portas"),
]


@pytest.mark.parametrize(("opening", "changes", "message"), INVALID)
def test_invalid_positions_are_refused(
    client: TestClient,
    admin_headers: dict[str, str],
    url: str,
    opening: dict[str, Any],
    changes: dict[str, Any],
    message: str,
) -> None:
    refused = client.post(f"{url}/rooms", headers=admin_headers, json=_room(opening, **changes))
    assert refused.status_code == 422 and message in refused.text
    # The same when editing, and nothing is saved
    room = client.post(f"{url}/rooms", headers=admin_headers, json=_room(DOOR)).json()
    path = f"{url}/rooms/{room['id']}"
    refused = client.put(path, headers=admin_headers, json=_room(opening, **changes))
    assert refused.status_code == 422 and message in refused.text
    assert client.get(url, headers=admin_headers).json()["rooms"] == [room]


def test_a_measure_edited_alone_is_checked_with_the_saved_openings(
    client: TestClient, admin_headers: dict[str, str], url: str
) -> None:
    body = _room({**DOOR, "wall": "SUPERIOR", "offset_m": 2.0})
    room = client.post(f"{url}/rooms", headers=admin_headers, json=body).json()
    path = f"{url}/rooms/{room['id']}"
    for changes in ({"width_m": 2.7}, {"surface_type": "MURO"}):
        refused = client.put(path, headers=admin_headers, json=changes)
        assert refused.status_code == 422 and refused.json()["detail"].startswith("Porta 1: ")
    assert client.get(url, headers=admin_headers).json()["rooms"] == [room]
    for changes in ({"length_m": 1.0}, {"name": "Outra"}, {"width_m": 2.8}, {"extras_config": None}):
        assert client.put(path, headers=admin_headers, json=changes).status_code == 200


def test_the_position_changes_no_figure(client: TestClient, admin_headers: dict[str, str], url: str) -> None:
    plain = [DOOR, {**WINDOW, "quantity": 2}, {**DOOR, "label": "Varanda"}]
    placed = [
        {**DOOR, "wall": "INFERIOR", "offset_m": 0.3, "door_type": "CORRER", "door_side": "FIM", "door_swing": "FORA"},
        {**WINDOW, "quantity": 2, "wall": "ESQUERDA"},
        {**DOOR, "label": "Varanda", "wall": "SUPERIOR", "offset_m": 1.0},
    ]
    room = client.post(f"{url}/rooms", headers=admin_headers, json=_room(*plain)).json()

    def outputs() -> tuple[Any, ...]:
        saved = client.get(url, headers=admin_headers).json()["rooms"][0]
        csv = client.get(f"{url}/export/csv", headers=admin_headers)
        pdf = client.get(f"{url}/export/pdf", headers=admin_headers)
        assert pdf.content.startswith(b"%PDF-")
        shopping = client.get(f"{url}/shopping-list", headers=admin_headers).json()  # with the WhatsApp text
        return saved["calculation"], shopping, csv.content, len(pdf.content)

    before = outputs()
    changed = client.put(f"{url}/rooms/{room['id']}", headers=admin_headers, json=_room(*placed))
    assert changed.status_code == 200
    after = outputs()
    assert before[:3] == after[:3]
    assert abs(before[3] - after[3]) < 50  # the creation time and the identifier of the file vary
    header = next(line for line in after[2].decode("utf-8-sig").splitlines() if line.startswith("Categoria;"))
    assert len(header.split(";")) == 6


def test_every_template_is_saved_with_the_same_figures(
    client: TestClient, admin_headers: dict[str, str], url: str
) -> None:
    rooms = [t["room"] for t in ROOM_TEMPLATES.values()]
    rooms += [room for t in PROJECT_TEMPLATES.values() for room in t["rooms"]]
    assert len(rooms) == 11
    for template in rooms:
        body = {**deepcopy(template), "name": "Modelo"}
        saved = client.post(f"{url}/rooms", headers=admin_headers, json=body)
        assert saved.status_code == 201, saved.text
        again = client.put(f"{url}/rooms/{saved.json()['id']}", headers=admin_headers, json=saved.json())
        assert again.json()["calculation"] == saved.json()["calculation"]
        assert again.json()["calculation"]["geometry"]["openings_area_m2"] == template["openings_area_m2"]
