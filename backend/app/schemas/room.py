"""Room / Surface CRUD schemas."""

from datetime import datetime
from typing import Self

from pydantic import BaseModel, Field, model_validator

from app.schemas.calculation import (
    ExtrasConfig,
    MasonryConfig,
    PaintingConfig,
    PlasterConfig,
    RoomCalculationSummary,
    SurfaceType,
    TilingConfig,
)
from app.schemas.fields import RoomName

WALL_LABELS = {
    "SUPERIOR": "superior", "INFERIOR": "inferior", "ESQUERDA": "esquerda", "DIREITA": "direita", "FRONTAL": "frontal",
}


def check_opening_positions(
    surface_type: SurfaceType, width_m: float, length_m: float, extras: ExtrasConfig | None
) -> None:
    """Refuses an opening on a wall that the room does not have, or that is longer than its wall."""
    for number, opening in enumerate(extras.openings if extras else [], start=1):
        if opening.wall is None:
            continue
        name = f"{opening.kind.capitalize()} {number}"
        if (opening.wall == "FRONTAL") != (surface_type == "MURO"):
            where = "um muro só tem a parede frontal" if surface_type == "MURO" else "a parede frontal é só de muro"
            raise ValueError(f"{name}: {where}.")
        wall_m = width_m if opening.wall in ("SUPERIOR", "INFERIOR") else length_m
        if (opening.offset_m or 0.0) + opening.width_m * opening.quantity > wall_m + 1e-6:
            raise ValueError(
                f"{name}: a distância mais a largura passam do comprimento da parede {WALL_LABELS[opening.wall]}."
            )


class RoomConfigs(BaseModel):
    """Settings of the calculation modules, in JSON columns: one each, then a shared one for the others."""

    masonry_config: MasonryConfig | None = None
    plaster_config: PlasterConfig | None = None
    tiling_config: TilingConfig | None = None
    painting_config: PaintingConfig | None = None
    extras_config: ExtrasConfig | None = None


class RoomCreate(RoomConfigs):
    name: RoomName
    surface_type: SurfaceType = "AMBIENTE"
    width_m: float = Field(default=0.0, ge=0.0, le=500.0)
    length_m: float = Field(gt=0.0, le=500.0)
    ceiling_height_m: float = Field(default=2.7, gt=0.0, le=30.0)
    openings_area_m2: float = Field(default=0.0, ge=0.0, le=1000.0)

    @model_validator(mode="after")
    def _openings_fit_their_walls(self) -> Self:
        check_opening_positions(self.surface_type, self.width_m, self.length_m, self.extras_config)
        return self


class RoomUpdate(RoomConfigs):
    # Optional, but an explicit null is invalid: these columns are required
    name: RoomName = Field(default=None)
    surface_type: SurfaceType = Field(default=None)
    width_m: float = Field(default=None, ge=0.0, le=500.0)
    length_m: float = Field(default=None, gt=0.0, le=500.0)
    ceiling_height_m: float = Field(default=None, gt=0.0, le=30.0)
    openings_area_m2: float = Field(default=None, ge=0.0, le=1000.0)


class RoomOut(RoomConfigs):
    id: str
    project_id: str
    name: str
    surface_type: SurfaceType
    width_m: float
    length_m: float
    ceiling_height_m: float
    openings_area_m2: float
    calculation: RoomCalculationSummary
    created_at: datetime
    updated_at: datetime
