"""Calculation configuration and result schemas for all 4 construction modules."""

from typing import Literal
from pydantic import BaseModel, Field

BlockType = Literal[
    "CERAMICO_9x19x19",
    "CERAMICO_14x19x19",
    "CONCRETO_14x19x39",
    "TIJOLO_MACICO",
]
MortarMix = Literal["1:3", "1:4", "1:6", "1:2:8", "1:1:6"]
LayingPattern = Literal["RETO", "DIAGONAL"]
AdhesiveType = Literal["AC-I", "AC-II", "AC-III"]
PuttyType = Literal["NENHUMA", "MASSA_CORRIDA", "MASSA_ACRILICA"]
SurfaceType = Literal["AMBIENTE", "MURO"]
ConstructionStage = Literal["ALVENARIA", "REVESTIMENTO_BASE", "PISOS_AZULEJOS", "PINTURA"]


class MasonryConfig(BaseModel):
    enabled: bool = False
    block_type: BlockType = "CERAMICO_9x19x19"
    mortar_mix: MortarMix = "1:6"
    loss_pct: float = Field(default=10.0, ge=0.0, le=50.0)


class PlasterLayerConfig(BaseModel):
    enabled: bool = False
    thickness_mm: float = Field(default=20.0, gt=0.0, le=150.0)
    mix: MortarMix = "1:6"
    faces: int = Field(default=1, ge=1, le=2)


class PlasterConfig(BaseModel):
    enabled: bool = False
    chapisco: PlasterLayerConfig = Field(
        default_factory=lambda: PlasterLayerConfig(enabled=True, thickness_mm=5.0, mix="1:3", faces=1)
    )
    reboco: PlasterLayerConfig = Field(
        default_factory=lambda: PlasterLayerConfig(enabled=True, thickness_mm=20.0, mix="1:6", faces=1)
    )
    contrapiso: PlasterLayerConfig = Field(
        default_factory=lambda: PlasterLayerConfig(enabled=False, thickness_mm=40.0, mix="1:4", faces=1)
    )
    loss_pct: float = Field(default=10.0, ge=0.0, le=50.0)


class TilingConfig(BaseModel):
    enabled: bool = False
    floor_enabled: bool = True
    wall_enabled: bool = False
    wall_tile_height_m: float | None = Field(default=None, gt=0.0, le=20.0)
    laying_pattern: LayingPattern = "RETO"
    loss_pct: float | None = Field(default=None, ge=0.0, le=50.0)
    box_area_m2: float = Field(default=2.0, gt=0.1, le=20.0)
    adhesive_type: AdhesiveType = "AC-II"
    adhesive_consumption_kg_m2: float = Field(default=5.0, gt=0.5, le=20.0)
    grout_consumption_kg_m2: float = Field(default=0.5, gt=0.05, le=5.0)


class PaintingConfig(BaseModel):
    enabled: bool = False
    include_walls: bool = True
    include_ceiling: bool = True
    wall_faces: int = Field(default=1, ge=1, le=2)
    coats: int = Field(default=2, ge=1, le=6)
    include_sealer: bool = True
    sealer_yield_m2_per_l: float = Field(default=10.0, gt=1.0, le=40.0)
    putty_type: PuttyType = "MASSA_CORRIDA"
    putty_consumption_kg_m2: float = Field(default=1.0, gt=0.1, le=10.0)
    paint_yield_m2_per_l: float = Field(default=10.0, gt=1.0, le=40.0)
    loss_pct: float = Field(default=5.0, ge=0.0, le=50.0)


class RoomGeometryResult(BaseModel):
    surface_type: SurfaceType
    perimeter_m: float
    gross_wall_area_m2: float
    net_wall_area_m2: float
    floor_area_m2: float
    ceiling_area_m2: float


class MasonryResult(BaseModel):
    block_type: BlockType
    block_label: str
    mortar_mix: MortarMix
    loss_pct: float
    net_wall_area_m2: float
    blocks_count: int  # rounded up for this room alone
    blocks_exact: float  # unrounded demand, summed across the whole project
    mortar_volume_m3: float
    cement_kg: float
    cement_bags_50kg: int
    sand_m3: float
    lime_kg: float
    lime_bags_20kg: int


class PlasterLayerResult(BaseModel):
    name: str
    area_m2: float
    thickness_mm: float
    mix: MortarMix
    volume_m3: float
    cement_kg: float
    sand_m3: float
    lime_kg: float


class PlasterResult(BaseModel):
    loss_pct: float
    layers: list[PlasterLayerResult]
    total_volume_m3: float
    cement_kg: float
    cement_bags_50kg: int
    sand_m3: float
    lime_kg: float
    lime_bags_20kg: int


class TilingResult(BaseModel):
    laying_pattern: LayingPattern
    loss_pct: float
    floor_area_m2: float
    wall_area_m2: float
    net_area_m2: float
    net_area_exact_m2: float = Field(exclude=True)  # internal: partial walls may need more decimals
    area_with_loss_m2: float
    box_area_m2: float
    boxes_count: int
    adhesive_type: AdhesiveType
    adhesive_kg: float
    adhesive_bags_20kg: int
    grout_kg: float


class PaintingResult(BaseModel):
    loss_pct: float
    paintable_area_m2: float
    coats: int
    sealer_liters: float
    sealer_cans_18l: int
    sealer_gallons_3_6l: int
    putty_type: PuttyType
    putty_kg: float
    putty_pails_25kg: int
    paint_liters: float
    paint_cans_18l: int
    paint_gallons_3_6l: int
    paint_packaging: str  # PT-BR text ready for display, e.g. "7 latas de 18 L"


class RoomCalculationSummary(BaseModel):
    geometry: RoomGeometryResult
    masonry: MasonryResult | None = None
    plaster: PlasterResult | None = None
    tiling: TilingResult | None = None
    painting: PaintingResult | None = None


class CalculationTerm(BaseModel):
    """One `base x consumption` product, e.g. the walls of a room or a single mortar layer."""

    label: str
    base_quantity: float
    base_unit: str
    consumption: float
    consumption_unit: str
    expression: str  # PT-BR text, e.g. "46,00 m² × 25 un/m²"


class CalculationParcel(BaseModel):
    """Share of one room in an item: sum of the terms, plus its own loss."""

    room_id: str
    room_name: str
    terms: list[CalculationTerm]
    loss_pct: float
    net_quantity: float  # before loss
    subtotal: float  # with loss, before the final rounding
    unit: str
    formula: str


class ItemCalculation(BaseModel):
    net_quantity: float  # whole project, before loss
    unrounded_quantity: float  # whole project, with loss: the sum of the parcels' subtotals
    unit: str  # unit of the demand (kg, m²...), which may differ from the purchase unit
    rounding: str
    parcels: list[CalculationParcel]


class ShoppingListItem(BaseModel):
    category: str
    material: str
    specification: str
    quantity: float
    unit: str
    packaging_note: str | None = None
    stage: ConstructionStage | None = None
    calculation: ItemCalculation | None = None


class ShoppingListCategoryGroup(BaseModel):
    category: str
    items: list[ShoppingListItem]


class ShoppingListResponse(BaseModel):
    project_id: str
    project_name: str
    loss_override_pct: float | None = None
    room_count: int
    total_floor_area_m2: float
    total_wall_area_m2: float
    categories: list[ShoppingListCategoryGroup]
    items: list[ShoppingListItem]
    whatsapp_text: str | None = None  # ready to paste; None when the list is empty
