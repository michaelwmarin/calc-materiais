"""Room / Surface CRUD schemas."""

from datetime import datetime

from pydantic import BaseModel, Field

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
