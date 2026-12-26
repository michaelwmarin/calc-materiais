"""Project (Obra) and template schemas."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.element import ElementOut
from app.schemas.fields import ProjectName
from app.schemas.room import RoomCreate, RoomOut

UsageType = Literal["RESIDENCIAL", "COMERCIAL", "REFORMA"]


class ProjectCreate(BaseModel):
    name: ProjectName
    usage_type: UsageType = "RESIDENCIAL"
    notes: str | None = Field(default=None, max_length=4000)
    technical_responsible: str | None = Field(default=None, max_length=180)
    art_rrt_number: str | None = Field(default=None, max_length=80)
    permit_number: str | None = Field(default=None, max_length=80)
    address: str | None = Field(default=None, max_length=255)


class ProjectUpdate(BaseModel):
    # Optional, but an explicit null is invalid: these columns are required
    name: ProjectName = Field(default=None)
    usage_type: UsageType = Field(default=None)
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
    element_count: int = 0  # outside the rooms
    created_at: datetime
    updated_at: datetime


class ProjectDetailOut(ProjectSummaryOut):
    rooms: list[RoomOut] = Field(default_factory=list)
    elements: list[ElementOut] = Field(default_factory=list)


class ProjectTemplateOut(BaseModel):
    slug: str
    name: str
    usage_type: UsageType
    description: str
    rooms_count: int
    modules: list[str]


class RoomTemplateOut(BaseModel):
    slug: str
    name: str
    description: str
    modules: list[str]
    room: RoomCreate  # ready to fill the form and to be sent back as a new room
