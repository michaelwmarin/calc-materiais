"""Elements outside the rooms: settings, results and CRUD schemas.

A new type takes a code in `ElementType`, its settings in `config`, its pair of schemas here and its functions in app/services/elements.py.
"""

from datetime import datetime
from typing import Annotated, Any, Literal, Self

from pydantic import BaseModel, Field, model_validator

from app.schemas.calculation import LossPct, Rounded2, Rounded3, Rounded4
from app.schemas.fields import RoomName
from app.schemas.roof import RoofConfig, RoofResult

ElementType = Literal["CONCRETO", "TELHADO"]

ConcreteShape = Literal["SAPATA", "PILAR", "VIGA", "LAJE", "VOLUME"]
ConcreteSupply = Literal["OBRA", "USINADO"]
ConcreteMix = Literal["1:2:3", "1:2,5:3,5", "1:3:4", "CUSTOM"]
# What the piece is for: only a text. A new shape would keep the previous version from opening the project
ConcretePurpose = Literal["VERGA", "CALCADA"]
_PURPOSE_SHAPES: dict[ConcretePurpose, tuple[ConcreteShape, ...]] = {
    "VERGA": ("VIGA", "VOLUME"), "CALCADA": ("LAJE", "VOLUME"),
}
MAX_CONCRETE_M3 = 10_000

Meters = Annotated[float, Field(ge=0.01, le=500.0)]
BulkPerM3 = Annotated[float, Field(ge=0.0, le=2.0)]


class ConcreteConfig(BaseModel):
    """Concrete alone, without steel. Each shape uses only its own measures; the others are just kept."""

    shape: ConcreteShape = "SAPATA"
    purpose: ConcretePurpose | None = None
    quantity: int = Field(default=1, ge=1, le=1000)
    # SAPATA: length x width x height. PILAR: section (length x width) x height. VIGA: section (width x height) x length
    length_m: Meters = 0.8
    width_m: Meters = 0.8
    height_m: Meters = 0.3
    # LAJE: the area, or length x width without it, x thickness
    area_m2: float | None = Field(default=None, ge=0.01, le=10_000.0)
    thickness_mm: float = Field(default=100.0, ge=10.0, le=2000.0)
    volume_m3: float = Field(default=1.0, ge=0.01, le=MAX_CONCRETE_M3)
    supply: ConcreteSupply = "OBRA"
    mix: ConcreteMix = "1:2:3"
    # Only for the CUSTOM mix
    cement_kg_m3: float = Field(default=350.0, ge=50.0, le=800.0)
    sand_m3_m3: BulkPerM3 = 0.49
    gravel_m3_m3: BulkPerM3 = 0.74
    # Extra volume of damp sand, mixed on site with any mix. 0: the base mix, without correction
    sand_bulking_pct: float = Field(default=0.0, ge=0.0, le=40.0)
    loss_pct: LossPct = 5.0

    @model_validator(mode="after")
    def _purpose_fits_the_shape(self) -> Self:
        if self.purpose and self.shape not in _PURPOSE_SHAPES[self.purpose]:
            raise ValueError("A identificação da peça não combina com o formato escolhido.")
        return self

    @model_validator(mode="after")
    def _plausible_volume(self) -> Self:
        if self.quantity * self.unit_volume_m3 > MAX_CONCRETE_M3:
            raise ValueError("O volume do elemento passa do limite de 10.000 m³. Confira as medidas.")
        return self

    @property
    def unit_volume_m3(self) -> float:
        if self.shape == "VOLUME":
            return self.volume_m3
        if self.shape == "LAJE":
            area = self.length_m * self.width_m if self.area_m2 is None else self.area_m2
            return area * self.thickness_mm / 1000.0
        return self.length_m * self.width_m * self.height_m


class ConcreteResult(BaseModel):
    """Demands with loss. The materials are zero for the ready-mixed concrete."""

    volume_m3: Rounded4  # of every piece, before loss
    loss_pct: float
    volume_with_loss_m3: Rounded4
    cement_kg: Rounded2 = 0.0
    cement_bags_50kg: int = 0  # rounded up for this element alone
    sand_m3: Rounded3 = 0.0
    gravel_m3: Rounded3 = 0.0
    water_liters: Rounded2 = 0.0  # an estimate, never bought


class ConcreteElementCreate(BaseModel):
    element_type: Literal["CONCRETO"]
    name: RoomName
    config: ConcreteConfig


class RoofElementCreate(BaseModel):
    element_type: Literal["TELHADO"]
    name: RoomName
    config: RoofConfig


ElementCreate = Annotated[ConcreteElementCreate | RoofElementCreate, Field(discriminator="element_type")]


class ElementUpdate(BaseModel):
    # Optional, but an explicit null is invalid. The type does not change: it is only checked, when sent
    element_type: ElementType = Field(default=None)
    name: RoomName = Field(default=None)
    config: dict[str, Any] = Field(default=None)  # validated by the type of the saved element


class _SavedElement(BaseModel):
    id: str
    project_id: str
    created_at: datetime
    updated_at: datetime


class ConcreteElementOut(_SavedElement, ConcreteElementCreate):
    calculation: ConcreteResult


class RoofElementOut(_SavedElement, RoofElementCreate):
    calculation: RoofResult


ElementOut = Annotated[ConcreteElementOut | RoofElementOut, Field(discriminator="element_type")]
