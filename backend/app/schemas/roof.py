"""Settings and result of a roof, kept in `project_elements`."""

import math
from typing import Annotated, Any, Literal, Self

from pydantic import BaseModel, Field, model_validator

from app.schemas.calculation import LossPct, Rounded2, Rounded4

RoofSystem = Literal["CERAMICA", "FIBROCIMENTO", "METALICA"]
RoofBase = Literal["PROJECAO", "AREA"]
MetalModel = Literal["SIMPLES", "TERMOACUSTICA"]
MetalSale = Literal["M2", "METRO"]
SaleUnit = Literal["BARRA", "METRO"]
MAX_ROOF_M2 = 20_000

# What changes with the covering; everything else has the same default for the three
SYSTEM_DEFAULTS: dict[str, dict[str, float]] = {
    "CERAMICA": {"slope_pct": 30.0, "loss_pct": 10.0, "purlin_spacing_m": 1.8},
    "FIBROCIMENTO": {"slope_pct": 12.0, "loss_pct": 5.0, "purlin_spacing_m": 1.6},
    "METALICA": {"slope_pct": 8.0, "loss_pct": 5.0, "purlin_spacing_m": 1.6},
}

Side = Annotated[float, Field(ge=0.1, le=500.0)]
Spacing = Annotated[float, Field(ge=0.05, le=10.0)]
BarLength = Annotated[float, Field(ge=0.5, le=12.0)]
Overlap = Annotated[float, Field(ge=0.0, le=2.0)]
RunLength = Annotated[float, Field(ge=0.0, le=2000.0)]


class RoofConfig(BaseModel):
    """One covering per element. Whatever its system or its switches do not use is just kept."""

    system: RoofSystem  # required: settings of another type of element are refused
    base: RoofBase = "PROJECAO"
    # PROJECAO: the plan of the building, plus the eave on its four sides, times the slope factor
    length_m: Side = 10.0
    width_m: Side = 6.0
    eave_m: float = Field(default=0.5, ge=0.0, le=5.0)
    waters: Literal[1, 2, 4] = 2
    slope_pct: float = Field(default=30.0, ge=0.0, le=200.0)
    # AREA: already sloped, for L-shaped and other roofs
    area_m2: float = Field(default=60.0, ge=0.1, le=MAX_ROOF_M2)
    loss_pct: LossPct = 10.0

    # Ceramic
    tiles_un_m2: float = Field(default=16.0, ge=1.0, le=100.0)
    # Fibre cement: the whole sheet and what the next ones cover of it
    sheet_width_m: float = Field(default=1.1, ge=0.2, le=3.0)
    sheet_length_m: float = Field(default=2.44, ge=0.3, le=12.0)
    side_overlap_m: Overlap = 0.05
    end_overlap_m: Overlap = 0.2
    # Metal, sold by the sloped m² or by the meter of a sheet with this useful width
    metal_model: MetalModel = "SIMPLES"
    metal_sale: MetalSale = "M2"
    metal_width_m: float = Field(default=1.0, ge=0.2, le=3.0)

    ridge_enabled: bool = False
    ridge_length_m: Annotated[float, Field(ge=0.01, le=2000.0)] | None = None  # None: from the waters
    ridge_un_m: float = Field(default=3.0, ge=0.1, le=20.0)  # ceramic
    ridge_piece_m: float = Field(default=1.05, ge=0.1, le=12.0)  # fibre cement: useful length of a piece
    ridge_sale: SaleUnit = "BARRA"  # metal
    ridge_bar_m: BarLength = 3.0

    # Fibre cement and metal
    fixers_enabled: bool = False
    fixers_un_sheet: float = Field(default=4.0, ge=0.1, le=50.0)
    fixers_un_m2: float = Field(default=4.0, ge=0.1, le=50.0)

    battens_enabled: bool = False
    batten_spacing_m: Spacing = 0.35
    batten_bar_m: BarLength = 3.0
    rafters_enabled: bool = False
    rafter_spacing_m: Spacing = 0.5
    rafter_bar_m: BarLength = 4.0
    purlins_enabled: bool = False
    purlin_spacing_m: Spacing = 1.6
    purlin_bar_m: BarLength = 4.0
    wood_loss_pct: LossPct | None = None  # None: the one of the element

    gutter_enabled: bool = False
    gutter_length_m: RunLength = 0.0
    flashing_enabled: bool = False
    flashing_length_m: RunLength = 0.0
    trim_sale: SaleUnit = "BARRA"  # gutters and flashings
    trim_bar_m: BarLength = 3.0
    trim_loss_pct: LossPct | None = None  # None: the one of the element

    @model_validator(mode="before")
    @classmethod
    def _defaults_of_the_system(cls, data: Any) -> Any:
        if isinstance(data, dict) and isinstance(system := data.get("system"), str):
            return {**SYSTEM_DEFAULTS.get(system, {}), **data}
        return data

    @model_validator(mode="after")
    def _plausible_measures(self) -> Self:
        if self.system == "FIBROCIMENTO" and min(self.useful_sheet_m) < 0.1:
            raise ValueError("A sobreposição da telha ocupa a chapa quase inteira. Confira as medidas.")
        if self.sloped_area_m2 > MAX_ROOF_M2:
            raise ValueError("A área do telhado passa do limite de 20.000 m². Confira as medidas.")
        return self

    @property
    def sides_with_eaves_m(self) -> tuple[float, float]:
        return self.length_m + 2 * self.eave_m, self.width_m + 2 * self.eave_m

    @property
    def slope_factor(self) -> float:
        return math.sqrt(1.0 + (self.slope_pct / 100.0) ** 2)

    @property
    def sloped_area_m2(self) -> float:
        if self.base == "AREA":
            return self.area_m2
        length, width = self.sides_with_eaves_m
        return length * width * self.slope_factor

    @property
    def useful_sheet_m(self) -> tuple[float, float]:
        return self.sheet_width_m - self.side_overlap_m, self.sheet_length_m - self.end_overlap_m

    @property
    def suggested_ridge_m(self) -> float:
        """Two waters: the longest side. Four, with the same slope: the ridge and the four hips."""
        if self.base == "AREA" or self.waters == 1:
            return 0.0
        length, width = self.sides_with_eaves_m
        if self.waters == 2:
            return max(length, width)
        return abs(length - width) + 2 * min(length, width) * math.sqrt(2.0 + (self.slope_pct / 100.0) ** 2)


class RoofMaterialOut(BaseModel):
    """What this roof alone would take, rounded up; the shopping list rounds the whole project."""

    material: str
    text: str  # quantity and unit, such as `85 barras de 3,00 m`
    loss_pct: float


class RoofResult(BaseModel):
    projected_area_m2: Rounded2 | None  # with the eaves; None when the sloped area is informed
    slope_factor: Rounded4 | None
    sloped_area_m2: Rounded2
    ridge_length_m: Rounded2  # in use: informed or suggested; zero without the ridge
    materials: list[RoofMaterialOut]
