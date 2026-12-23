"""Project (Obra) and template schemas."""

from datetime import datetime
from typing import Literal
from pydantic import BaseModel, Field

from app.schemas.room import RoomOut

UsageType = Literal["RESIDENCIAL", "COMERCIAL", "REFORMA"]


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=180)
    usage_type: UsageType = "RESIDENCIAL"
    notes: str | None = Field(default=None, max_length=4000)
    technical_responsible: str | None = Field(default=None, max_length=180)
    art_rrt_number: str | None = Field(default=None, max_length=80)
    permit_number: str | None = Field(default=None, max_length=80)
    address: str | None = Field(default=None, max_length=255)


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=180)
    usage_type: UsageType | None = None
    notes: str | None = Field(default=None, max_length=4000)
    technical_responsible: str | None = Field(default=None, max_length=180)
    art_rrt_number: str | None = Field(default=None, max_length=80)
    permit_number: str | None = Field(default=None, max_length=80)
    address: str | None = Field(default=None, max_length=255)


class ProjectSummaryOut(BaseModel):
    id: str
    name: str
    usage_type: UsageType
    notes: str | None = None
    technical_responsible: str | None = None
    art_rrt_number: str | None = None
    permit_number: str | None = None
    address: str | None = None
    room_count: int = 0
    created_at: datetime
    updated_at: datetime


class ProjectDetailOut(ProjectSummaryOut):
    rooms: list[RoomOut] = Field(default_factory=list)


class ProjectTemplateOut(BaseModel):
    slug: str
    name: str
    usage_type: UsageType
    description: str
    rooms_count: int
    modules: list[str]
