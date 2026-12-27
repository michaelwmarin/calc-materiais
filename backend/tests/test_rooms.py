"""Fields of a room: one list for creating, editing, duplicating, cloning and serializing."""

from typing import Any

from fastapi.testclient import TestClient
import pytest

from app.models.room import Room
from app.schemas.room import RoomCreate, RoomOut, RoomUpdate
from app.services import rooms as room_service
from app.services.stages import MODULE_LABELS

# Every field away from its default, so that one left behind shows up
FULL: dict[str, Any] = {
    "name": "Lavabo", "surface_type": "MURO", "width_m": 1.25, "length_m": 2.35, "ceiling_height_m": 2.45,
    "openings_area_m2": 1.15,
    "masonry_config": {"enabled": True, "block_type": "TIJOLO_MACICO", "mortar_mix": "1:2:8", "loss_pct": 7.0},
    "plaster_config": {
        "enabled": True,
        "chapisco": {"enabled": True, "thickness_mm": 6.0, "mix": "1:4", "faces": 2},
        "reboco": {"enabled": False, "thickness_mm": 25.0, "mix": "1:2:8", "faces": 2},
        "contrapiso": {
            "enabled": True, "thickness_mm": 35.0, "mix": "1:3", "faces": 1, "leveling_mm": 12.5, "loss_pct": 8.0,
        },
        "loss_pct": 11.0,
    },
    "tiling_config": {
        "enabled": True, "floor_enabled": False, "wall_enabled": True, "wall_tile_height_m": 1.5,
        "laying_pattern": "DIAGONAL", "loss_pct": 12.0, "box_area_m2": 1.5, "wall_box_area_m2": 1.75,
        "floor_reserve_boxes": 1, "wall_reserve_boxes": 2, "adhesive_type": "AC-III",
        "adhesive_consumption_kg_m2": 6.0, "grout_consumption_kg_m2": 0.4,
    },
    "painting_config": {
        "enabled": True, "include_walls": True, "include_ceiling": False, "wall_faces": 2, "coats": 3,
        "include_sealer": False, "sealer_yield_m2_per_l": 9.0, "putty_type": "MASSA_ACRILICA",
        "putty_consumption_kg_m2": 1.5, "paint_yield_m2_per_l": 8.0, "loss_pct": 6.0,
    },
    "extras_config": {
        "openings": [
            {"kind": "porta", "width_m": 0.7, "height_m": 2.1, "quantity": 1, "label": "Entrada",
             "wall": "FRONTAL", "offset_m": 0.4,
             "door_type": "ABRIR", "door_side": "FIM", "door_swing": "FORA"},
            {"kind": "janela", "width_m": 0.6, "height_m": 0.6, "quantity": 2, "label": "",
             "wall": None, "offset_m": None, "door_type": None, "door_side": None, "door_swing": None},
        ],
        "openings_source": "MANUAL",
        "finishes": {
            "enabled": True,
            "baseboard": {
                "enabled": False, "unit": "METRO", "bar_length_m": 3.0, "height_cm": 10.0, "doors_width_m": 1.4,
                "loss_pct": 8.0,
            },
            "threshold": {
                "enabled": True, "unit": "METRO", "quantity": 2, "width_m": 0.9, "depth_cm": 14.0, "loss_pct": 5.0,
            },
            "sill": {"enabled": True, "unit": "METRO", "side_m": 0.03, "depth_cm": 17.0, "loss_pct": 4.0},
        },
        "waterproofing": {
            "enabled": True, "system": "MANTA_ASFALTICA", "upturn_enabled": False, "upturn_height_m": 0.4,
            "reinforcement_enabled": True, "reinforcement_width_m": 0.3, "reinforcement_extra_m2": 0.5,
            "reinforcement_roll_m2": 25.0, "reinforcement_loss_pct": 12.0,
            "doors_width_m": 0.8, "extra_area_m2": 3.5,
            "polymer": {"consumption_kg_m2": 4.0, "package_kg": 20.0, "loss_pct": 7.0},
            "sheet": {
                "roll_area_m2": 15.0, "overlap_pct": 12.0, "loss_pct": 3.0, "primer": False, "primer_l_m2": 0.4,
            },
            "acrylic": {"consumption_kg_m2": 1.5, "package_kg": 3.6, "loss_pct": 6.0},
            "protection": {"enabled": True, "thickness_mm": 25.0, "mix": "1:4", "loss_pct": 9.0},
        },
        "drywall_ceiling": {
            "enabled": True, "board_type": "RU", "board_size": "120x240", "perimeter_profile": "CANTONEIRA",
            "perimeter_bar_m": 2.5, "loss_pct": 8.0, "f530_m_m2": 2.0, "f530_bar_m": 6.0, "hangers_un_m2": 2.0,
            "screws_un_m2": 16.0, "finishing": False, "tape_m_m2": 1.6, "tape_roll_m": 150.0,
            "compound_kg_m2": 0.5, "compound_pail_kg": 5.0, "joiners_enabled": True, "joiners_un_bar": 2.0,
            "metal_screws_enabled": True, "metal_screws_un_m2": 3.0, "anchors_enabled": True, "anchors_un_hanger": 2.0,
            "insulation_enabled": True, "insulation_type": "PET", "insulation_roll_m2": 12.0,
        },
        "drywall_wall": {
            "enabled": True, "source": "MANUAL", "manual_length_m": 4.5, "manual_height_m": 2.6,
            "manual_openings_m2": 1.7, "board_type": "RF", "board_size": "120x180", "boards_per_face": 2,
            "stud_spacing_cm": 40.0, "profile_mm": "70", "profile_bar_m": 6.0, "loss_pct": 8.0, "screws_un_m": 9.0,
            "metal_screws_un_m2": 3.0, "finishing": False, "tape_type": "TELADA", "tape_m_m2": 1.6,
            "tape_roll_m": 90.0, "compound_kg_m2": 0.6, "compound_pail_kg": 28.0, "insulation_enabled": True,
            "insulation_type": "ROCHA", "insulation_roll_m2": 9.6,
        },
    },
}


@pytest.fixture
def url(client: TestClient, admin_headers: dict[str, str]) -> str:
    body = {"name": "Casa", "usage_type": "REFORMA"}
    return f"/api/projects/{client.post('/api/projects', headers=admin_headers, json=body).json()['id']}"


def _saved(room: dict[str, Any]) -> dict[str, Any]:
    return {field: room[field] for field in room_service.ROOM_FIELDS}


def test_the_list_matches_the_table_and_the_schemas() -> None:
    fields = set(room_service.ROOM_FIELDS)
    assert fields == set(FULL)
    assert fields == set(Room.__table__.columns.keys()) - {"id", "project_id", "created_at", "updated_at"}
    assert fields == set(RoomUpdate.model_fields)
    assert fields == set(RoomOut.model_fields) - {"id", "project_id", "calculation", "created_at", "updated_at"}
    # Every module with its own column; the others share the generic one
    assert set(MODULE_LABELS) == set(room_service.ROOM_CONFIG_FIELDS) - {"extras_config"}
    assert set(RoomCreate.model_fields) == fields


def test_create_edit_and_duplicate_keep_every_field(
    client: TestClient, admin_headers: dict[str, str], url: str
) -> None:
    created = client.post(f"{url}/rooms", headers=admin_headers, json=FULL)
    assert created.status_code == 201
    assert _saved(created.json()) == FULL

    blank = client.post(f"{url}/rooms", headers=admin_headers, json={"name": " Hall ", "length_m": 1}).json()
    assert blank["name"] == "Hall" and blank["plaster_config"] is None
    edited = client.put(f"{url}/rooms/{blank['id']}", headers=admin_headers, json={**FULL, "name": "Hall"})
    assert _saved(edited.json()) == {**FULL, "name": "Hall"}

    copy = client.post(f"{url}/duplicate", headers=admin_headers).json()
    assert [_saved(room) for room in copy["rooms"]] == [FULL, {**FULL, "name": "Hall"}]
    assert copy["rooms"][0]["calculation"] == created.json()["calculation"]


def test_a_copy_shares_no_settings_with_the_original() -> None:
    room = Room(id="r", project_id="p", **FULL)
    copy = room_service.copy_room_values(room)
    assert copy == FULL
    copy["plaster_config"]["contrapiso"]["thickness_mm"] = 99
    assert room.plaster_config == FULL["plaster_config"]
    template = {"name": "Sala", "length_m": 2.0, "plaster_config": {"enabled": True}, "slug": "x"}
    assert room_service.room_from_template(template) == {k: template[k] for k in ("name", "length_m", "plaster_config")}
