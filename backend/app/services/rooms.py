"""Everything that goes through all the fields of a room, listed once, in `RoomCreate`."""

from collections.abc import Mapping
from copy import deepcopy
from typing import Any

from app.models.room import Room
from app.schemas.calculation import ExtrasConfig, RoomCalculationSummary
from app.schemas.room import RoomConfigs, RoomCreate, RoomOut
from app.services.calculator import calculate_room
from app.services.finishes import effective_openings_area

ROOM_CONFIG_FIELDS = tuple(RoomConfigs.model_fields)
ROOM_FIELDS = tuple(RoomCreate.model_fields)
_CALCULATION_FIELDS = tuple(field for field in ROOM_FIELDS if field != "name")


def room_from_payload(payload: RoomCreate) -> dict[str, Any]:
    """Column values of a room that has just been filled in."""
    return {**payload.model_dump(), "name": payload.name.strip()}


def room_from_template(template: Mapping[str, Any]) -> dict[str, Any]:
    """Column values of a template room; what it does not mention stays with the column defaults."""
    return {field: deepcopy(template[field]) for field in ROOM_FIELDS if field in template}


def copy_room_values(room: Room) -> dict[str, Any]:
    """Column values of a copy that shares nothing with the original."""
    return {field: deepcopy(getattr(room, field)) for field in ROOM_FIELDS}


def calculate_stored_room(room: Room, loss_override_pct: float | None = None) -> RoomCalculationSummary:
    values = {field: getattr(room, field) for field in _CALCULATION_FIELDS}
    return calculate_room(**values, loss_override_pct=loss_override_pct)


def room_openings_area(room: Room) -> float:
    """The area taken from the walls, from the list of openings or from the manual figure."""
    extras = ExtrasConfig.model_validate(room.extras_config) if room.extras_config else None
    return effective_openings_area(room.openings_area_m2, extras)


def serialize_room(room: Room) -> RoomOut:
    values = {field: getattr(room, field) for field in ROOM_FIELDS}
    # An empty configuration is the same as none
    values.update({field: values[field] or None for field in ROOM_CONFIG_FIELDS})
    return RoomOut.model_validate(
        {
            **values,
            "id": room.id,
            "project_id": room.project_id,
            "calculation": calculate_stored_room(room),
            "created_at": room.created_at,
            "updated_at": room.updated_at,
        }
    )
