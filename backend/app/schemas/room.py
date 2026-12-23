"""Room / Surface CRUD schemas."""

from datetime import datetime
from pydantic import BaseModel, Field

from app.schemas.calculation import (
    MasonryConfig,
    PaintingConfig,
    PlasterConfig,
    RoomCalculationSummary,
    SurfaceType,
    TilingConfig,
)


class RoomCreate(BaseModel):
    name: str = Field(min_length=1, max_length=140)
    surface_type: SurfaceType = "AMBIENTE"
    width_m: float = Field(default=0.0, ge=0.0, le=500.0)
    length_m: float = Field(gt=0.0, le=500.0)
    ceiling_height_m: float = Field(default=2.7, gt=0.0, le=30.0)
    openings_area_m2: float = Field(default=0.0, ge=0.0, le=1000.0)
    masonry_config: MasonryConfig | None = None
    plaster_config: PlasterConfig | None = None
    tiling_config: TilingConfig | None = None
    painting_config: PaintingConfig | None = None


class RoomUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=140)
    surface_type: SurfaceType | None = None
    width_m: float | None = Field(default=None, ge=0.0, le=500.0)
    length_m: float | None = Field(default=None, gt=0.0, le=500.0)
    ceiling_height_m: float | None = Field(default=None, gt=0.0, le=30.0)
    openings_area_m2: float | None = Field(default=None, ge=0.0, le=1000.0)
    masonry_config: MasonryConfig | None = None
    plaster_config: PlasterConfig | None = None
    tiling_config: TilingConfig | None = None
    painting_config: PaintingConfig | None = None


class RoomOut(BaseModel):
    id: str
    project_id: str
    name: str
    surface_type: SurfaceType
    width_m: float
    length_m: float
    ceiling_height_m: float
    openings_area_m2: float
    masonry_config: MasonryConfig | None = None
    plaster_config: PlasterConfig | None = None
    tiling_config: TilingConfig | None = None
    painting_config: PaintingConfig | None = None
    calculation: RoomCalculationSummary
    created_at: datetime
    updated_at: datetime
