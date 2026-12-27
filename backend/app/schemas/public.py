"""Quick calculator, open to visitors: one room in, its materials out. Nothing here is stored."""

import math
from typing import Any, Self

from pydantic import BaseModel, ConfigDict, model_validator

from app.schemas.calculation import ConstructionStage, SurfaceType
from app.schemas.room import RoomCreate


def _has_only_finite_numbers(value: Any) -> bool:
    if isinstance(value, dict):
        return all(map(_has_only_finite_numbers, value.values()))
    if isinstance(value, list):
        return all(map(_has_only_finite_numbers, value))
    return not isinstance(value, float) or math.isfinite(value)


class PublicRoom(RoomCreate):
    """A single room, with the limits of a saved one. `rooms`, `project_id` or any other field is refused."""

    model_config = ConfigDict(extra="forbid")

    @model_validator(mode="after")
    def _finite(self) -> Self:
        # JSON has no NaN, but the parser takes it, and it passes any comparison with a limit
        if not _has_only_finite_numbers(self.model_dump()):
            raise ValueError("Informe apenas números finitos.")
        return self


class PublicMaterial(BaseModel):
    material: str
    specification: str
    quantity: float
    unit: str
    quantity_text: str  # PT-BR, e.g. "1 saco de 50 kg"
    packaging_note: str | None = None
    # Short calculation memory
    formula: str | None = None
    rounding: str | None = None


class PublicStage(BaseModel):
    stage: ConstructionStage
    label: str
    items: list[PublicMaterial]


class PublicRoomSummary(BaseModel):
    name: str
    surface_type: SurfaceType
    floor_area_m2: float
    wall_area_m2: float  # without the openings
    openings_area_m2: float


class PublicCalculation(BaseModel):
    room: PublicRoomSummary
    item_count: int
    stages: list[PublicStage]
    cement_note: str | None = None  # total, when more than one stage uses cement
    whatsapp_text: str | None = None  # ready to paste; None when there is nothing to buy
    disclaimer: str
