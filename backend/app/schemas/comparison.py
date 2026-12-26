"""Comparison of two scenarios, side by side. Nothing here is stored."""

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.calculation import ConstructionStage
from app.schemas.room import RoomCreate


class ComparisonRequest(BaseModel):
    """Each scenario is a whole room, with the same limits as a room to be saved."""

    model_config = ConfigDict(extra="forbid")

    a: RoomCreate
    b: RoomCreate
    loss_override_pct: float | None = Field(default=None, ge=0.0, le=50.0)


class PurchaseUnit(BaseModel):
    """What gets a price in the shop, such as 3 of `saco de 50 kg`. Paint comes in up to two: cans and gallons."""

    unit: str  # in the singular
    quantity: float


class ComparedItem(BaseModel):
    item_key: str
    material: str
    specification: str
    quantity: float
    unit: str
    quantity_text: str  # PT-BR, e.g. "1 saco de 50 kg"
    packaging_note: str | None = None
    packages: list[PurchaseUnit]
    # Short calculation memory; a revision does not keep it
    formula: str | None = None
    rounding: str | None = None


class MaterialItem(ComparedItem):
    stage: ConstructionStage


class MaterialList(BaseModel):
    """One side of a comparison: calculated now, or read from a saved revision."""

    floor_area_m2: float
    wall_area_m2: float
    cement_note: str | None = None  # total, when more than one stage uses cement
    loss_override_pct: float | None = None
    items: list[MaterialItem]


class ComparisonRow(BaseModel):
    """One material. A missing side does not use it."""

    key: str
    stage: ConstructionStage
    same_product: bool  # one price serves both sides
    a: ComparedItem | None = None
    b: ComparedItem | None = None
    # B - A, only when both sides are measured in the same unit
    difference: float | None = None
    difference_pct: float | None = None


class ComparisonStage(BaseModel):
    stage: ConstructionStage
    label: str
    items_a: int
    items_b: int
    changed: int  # rows that are not the same on both sides


class ScenarioSummary(BaseModel):
    floor_area_m2: float
    wall_area_m2: float
    item_count: int
    cement_note: str | None = None  # total, when more than one stage uses cement


class ComparisonResponse(BaseModel):
    a: ScenarioSummary
    b: ScenarioSummary
    loss_override_pct: float | None = None
    stages: list[ComparisonStage]
    rows: list[ComparisonRow]
