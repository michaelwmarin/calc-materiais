"""Calculation configuration and result schemas for all the construction modules."""

from typing import Annotated, Literal, Self

from pydantic import BaseModel, Field, PlainSerializer, StringConstraints, model_validator

# Demands keep their full precision here, so that the shopping list adds up unrounded values; the API
# shows them with two to four decimals
Rounded2 = Annotated[float, PlainSerializer(lambda v: round(v, 2), return_type=float)]
Rounded3 = Annotated[float, PlainSerializer(lambda v: round(v, 3), return_type=float)]
Rounded4 = Annotated[float, PlainSerializer(lambda v: round(v, 4), return_type=float)]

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
BaseType = Literal["area", "linear", "unit", "volume"]
# Order, labels and modules of the stages: app/services/stages.py
ConstructionStage = Literal[
    "CONCRETO",
    "ALVENARIA",
    "TELHADO",
    "REVESTIMENTO_BASE",
    "IMPERMEABILIZACAO",
    "PISOS_AZULEJOS",
    "FORRO_DRYWALL",
    "RODAPES_SOLEIRAS",
    "PINTURA",
]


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


class ScreedConfig(PlasterLayerConfig):
    """Contrapiso. The defaults add nothing, so rooms saved before these fields keep their figures."""

    leveling_mm: float = Field(default=0.0, ge=0.0, le=100.0)  # average extra thickness, to level the base
    loss_pct: float | None = Field(default=None, ge=0.0, le=50.0)  # None: the loss of the whole module


class PlasterConfig(BaseModel):
    enabled: bool = False
    chapisco: PlasterLayerConfig = Field(
        default_factory=lambda: PlasterLayerConfig(enabled=True, thickness_mm=5.0, mix="1:3", faces=1)
    )
    reboco: PlasterLayerConfig = Field(
        default_factory=lambda: PlasterLayerConfig(enabled=True, thickness_mm=20.0, mix="1:6", faces=1)
    )
    contrapiso: ScreedConfig = Field(
        default_factory=lambda: ScreedConfig(enabled=False, thickness_mm=40.0, mix="1:4", faces=1)
    )
    loss_pct: float = Field(default=10.0, ge=0.0, le=50.0)


class TilingConfig(BaseModel):
    enabled: bool = False
    floor_enabled: bool = True
    wall_enabled: bool = False
    wall_tile_height_m: float | None = Field(default=None, gt=0.0, le=20.0)
    laying_pattern: LayingPattern = "RETO"
    loss_pct: float | None = Field(default=None, ge=0.0, le=50.0)
    box_area_m2: float = Field(default=2.0, gt=0.1, le=20.0)  # floor, and walls when theirs is unset
    wall_box_area_m2: float | None = Field(default=None, gt=0.1, le=20.0)
    # Whole boxes kept for future repairs, on top of the loss
    floor_reserve_boxes: int = Field(default=0, ge=0, le=100)
    wall_reserve_boxes: int = Field(default=0, ge=0, le=100)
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


MAX_OPENINGS = 30
OpeningKind = Literal["porta", "janela"]
# As seen on the plan: the first two run along the width and the next two along the length; FRONTAL, on a MURO
OpeningWall = Literal["SUPERIOR", "INFERIOR", "ESQUERDA", "DIREITA", "FRONTAL"]
DoorType = Literal["ABRIR", "ABRIR_DUPLA", "CORRER"]
DoorSide = Literal["INICIO", "FIM"]  # of the wall: left or top, and right or bottom
DoorSwing = Literal["DENTRO", "FORA"]
PieceUnit = Literal["UN", "METRO"]
DoorsSource = Literal["LISTA", "MANUAL", "NENHUM"]
LossPct = Annotated[float, Field(ge=0.0, le=50.0)]
DepthCm = Annotated[float, Field(ge=1.0, le=100.0)]


class Opening(BaseModel):
    kind: OpeningKind
    width_m: float = Field(gt=0.0, le=20.0)
    height_m: float = Field(gt=0.0, le=10.0)
    quantity: int = Field(default=1, ge=1, le=50)
    label: Annotated[str, StringConstraints(strip_whitespace=True, max_length=60)] = ""
    # Only for the 2D preview, never for the figures. Whether it fits the wall is checked in RoomCreate
    wall: OpeningWall | None = None
    offset_m: float | None = Field(default=None, ge=0.0, le=500.0)  # from the left or the top corner
    # Doors only, and also just for the preview. None keeps the drawing of the rooms saved without them
    door_type: DoorType | None = None
    door_side: DoorSide | None = None  # where the hinges are, or where a sliding door goes to
    door_swing: DoorSwing | None = None

    @model_validator(mode="after")
    def _door_fields_only_on_doors(self) -> Self:
        if self.kind != "porta" and (self.door_type or self.door_side or self.door_swing):
            raise ValueError("Tipo e abertura valem só para portas.")
        return self

    @model_validator(mode="after")
    def _offset_of_a_single_piece_on_a_wall(self) -> Self:
        if self.offset_m is not None:
            if self.wall is None:
                raise ValueError("Escolha a parede do vão para informar a distância do canto.")
            if self.quantity > 1:
                raise ValueError("A distância do canto vale só para vão com quantidade 1. Separe em linhas.")
        return self


class BaseboardConfig(BaseModel):
    enabled: bool = True
    unit: Literal["BARRA", "METRO"] = "BARRA"
    bar_length_m: float = Field(default=2.4, ge=0.5, le=12.0)
    height_cm: float = Field(default=7.0, ge=1.0, le=50.0)  # identifies the product, not used in the sum
    doors_width_m: float = Field(default=0.0, ge=0.0, le=100.0)  # only when the list has no doors
    loss_pct: LossPct = 10.0


class ThresholdConfig(BaseModel):
    """Soleira: one per door of the list or, without doors there, `quantity` pieces of `width_m`."""

    enabled: bool = False
    unit: PieceUnit = "UN"
    quantity: int = Field(default=0, ge=0, le=50)
    width_m: float = Field(default=0.8, gt=0.0, le=20.0)
    depth_cm: DepthCm = 15.0  # thickness of the wall: identifies the piece
    loss_pct: LossPct = 0.0


class SillConfig(BaseModel):
    """Peitoril: one per window of the list, longer than it by `side_m` on each side."""

    enabled: bool = False
    unit: PieceUnit = "UN"
    side_m: float = Field(default=0.05, ge=0.0, le=0.5)
    depth_cm: DepthCm = 15.0
    loss_pct: LossPct = 0.0


class FinishesConfig(BaseModel):
    enabled: bool = False
    baseboard: BaseboardConfig = Field(default_factory=BaseboardConfig)
    threshold: ThresholdConfig = Field(default_factory=ThresholdConfig)
    sill: SillConfig = Field(default_factory=SillConfig)


WaterproofingSystem = Literal["ARGAMASSA_POLIMERICA", "MANTA_ASFALTICA", "MEMBRANA_ACRILICA"]


class CoatingConfig(BaseModel):
    """Waterproofing applied in coats. The consumption is the total of them, from the technical sheet."""

    consumption_kg_m2: float = Field(default=3.0, ge=0.1, le=20.0)
    package_kg: float = Field(default=18.0, ge=0.5, le=50.0)
    loss_pct: LossPct = 10.0


class AcrylicConfig(CoatingConfig):
    consumption_kg_m2: float = Field(default=1.3, ge=0.1, le=20.0)


class SheetConfig(BaseModel):
    """Manta asfáltica. The overlap is part of the system, so the global loss does not replace it."""

    roll_area_m2: float = Field(default=10.0, ge=1.0, le=50.0)
    overlap_pct: LossPct = 10.0
    loss_pct: LossPct = 0.0
    primer: bool = True
    primer_l_m2: float = Field(default=0.35, ge=0.05, le=2.0)


class ProtectionConfig(BaseModel):
    """Proteção mecânica: mortar over the waterproofed floor."""

    enabled: bool = False
    thickness_mm: float = Field(default=30.0, ge=5.0, le=150.0)
    mix: Literal["1:3", "1:4"] = "1:3"
    loss_pct: LossPct = 10.0


class WaterproofingConfig(BaseModel):
    enabled: bool = False
    system: WaterproofingSystem = "ARGAMASSA_POLIMERICA"
    upturn_enabled: bool = True
    upturn_height_m: float = Field(default=0.3, ge=0.05, le=2.0)
    doors_width_m: float = Field(default=0.0, ge=0.0, le=100.0)  # only when the list has no doors
    extra_area_m2: float = Field(default=0.0, ge=0.0, le=500.0)  # e.g. the walls of a shower
    # Each system keeps its own figures; only the chosen one is calculated
    polymer: CoatingConfig = Field(default_factory=CoatingConfig)
    sheet: SheetConfig = Field(default_factory=SheetConfig)
    acrylic: AcrylicConfig = Field(default_factory=AcrylicConfig)
    protection: ProtectionConfig = Field(default_factory=ProtectionConfig)
    # Tela de reforço: a strip where the floor meets the walls, plus the drains and corners informed by hand.
    # Flat on purpose: f54f37c fails to compare a revision that has a group unknown to it
    reinforcement_enabled: bool = False
    reinforcement_width_m: float = Field(default=0.2, ge=0.05, le=2.0)
    reinforcement_extra_m2: float = Field(default=0.0, ge=0.0, le=500.0)
    reinforcement_roll_m2: float = Field(default=50.0, ge=1.0, le=500.0)
    reinforcement_loss_pct: LossPct = 10.0  # overlaps and cuts included


BoardType = Literal["ST", "RU", "RF"]
BoardSize = Literal["120x180", "120x240"]  # cm
PerimeterProfile = Literal["TABICA", "CANTONEIRA"]
BarLength = Annotated[float, Field(ge=0.5, le=12.0)]
PerSquareMeter = Annotated[float, Field(ge=0.1, le=20.0)]
InsulationType = Literal["VIDRO", "PET", "ROCHA"]
InsulationRoll = Annotated[float, Field(ge=1.0, le=100.0)]  # m²


class DrywallCeilingConfig(BaseModel):
    """Drywall ceiling on F530 profiles. The figures per m² vary with the manufacturer and the spacing."""

    enabled: bool = False
    board_type: BoardType = "ST"
    board_size: BoardSize = "120x180"
    perimeter_profile: PerimeterProfile = "TABICA"
    perimeter_bar_m: BarLength = 3.0
    loss_pct: LossPct = 10.0
    f530_m_m2: PerSquareMeter = 1.7
    f530_bar_m: BarLength = 3.0
    hangers_un_m2: PerSquareMeter = 1.5  # sets of rod and regulator
    screws_un_m2: float = Field(default=14.0, ge=1.0, le=100.0)  # GN25
    finishing: bool = True  # tape and compound for the joints
    tape_m_m2: PerSquareMeter = 1.5
    tape_roll_m: float = Field(default=50.0, ge=5.0, le=500.0)
    compound_kg_m2: float = Field(default=0.45, ge=0.05, le=5.0)
    compound_pail_kg: float = Field(default=15.0, ge=0.5, le=50.0)
    # Accessories. All off by default, so that the ceilings saved before them keep their figures. Flat on
    # purpose: d8c1144 fails to compare a revision that has a group unknown to it
    joiners_enabled: bool = False
    joiners_un_bar: float = Field(default=1.0, ge=0.1, le=10.0)  # união F530, per bar of the profile
    metal_screws_enabled: bool = False
    metal_screws_un_m2: PerSquareMeter = 2.0
    anchors_enabled: bool = False
    anchors_un_hanger: float = Field(default=1.0, ge=1.0, le=10.0)
    insulation_enabled: bool = False
    insulation_type: InsulationType = "VIDRO"
    insulation_roll_m2: InsulationRoll = 15.0


class DrywallWallConfig(BaseModel):
    """Drywall partition: one row of studs, boards on both faces. Commercial references, not a design."""

    enabled: bool = False
    # SUPERFICIE: every wall of the room, or the whole MURO, without its openings. MANUAL: the stretch below
    source: Literal["SUPERFICIE", "MANUAL"] = "SUPERFICIE"
    manual_length_m: float = Field(default=3.0, ge=0.1, le=500.0)
    manual_height_m: float = Field(default=2.7, ge=0.1, le=30.0)
    manual_openings_m2: float = Field(default=0.0, ge=0.0, le=1000.0)
    board_type: BoardType = "ST"
    board_size: BoardSize = "120x240"
    boards_per_face: int = Field(default=1, ge=1, le=2)
    stud_spacing_cm: float = Field(default=60.0, ge=20.0, le=60.0)
    profile_mm: Literal["48", "70", "90"] = "48"  # identifies the guides and the studs, not used in the sum
    profile_bar_m: BarLength = 3.0
    loss_pct: LossPct = 10.0
    screws_un_m: float = Field(default=7.5, ge=1.0, le=50.0)  # chapa no perfil, per meter of stud and face
    metal_screws_un_m2: PerSquareMeter = 2.0
    finishing: bool = True  # tape and compound for the joints of both faces
    tape_type: Literal["PAPEL", "TELADA"] = "PAPEL"
    tape_m_m2: PerSquareMeter = 1.5  # per face, as the compound
    tape_roll_m: float = Field(default=50.0, ge=5.0, le=500.0)
    compound_kg_m2: float = Field(default=0.45, ge=0.05, le=5.0)
    compound_pail_kg: float = Field(default=15.0, ge=0.5, le=50.0)
    insulation_enabled: bool = False
    insulation_type: InsulationType = "VIDRO"
    insulation_roll_m2: InsulationRoll = 15.0


class ExtrasConfig(BaseModel):
    """Contents of `rooms.extras_config`. A new module adds a field here, with a default that is off."""

    openings: list[Opening] = Field(default=[], max_length=MAX_OPENINGS)
    # Where the area taken from the walls comes from; an empty list always means the manual one
    openings_source: Literal["LISTA", "MANUAL"] = "LISTA"
    finishes: FinishesConfig = Field(default_factory=FinishesConfig)
    waterproofing: WaterproofingConfig | None = None
    drywall_ceiling: DrywallCeilingConfig | None = None
    drywall_wall: DrywallWallConfig | None = None


class RoomGeometryResult(BaseModel):
    surface_type: SurfaceType
    perimeter_m: float
    openings_area_m2: float = 0.0  # in use: from the list or the manual one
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
    mortar_volume_m3: Rounded4
    cement_kg: Rounded2
    cement_bags_50kg: int
    sand_m3: Rounded3
    lime_kg: Rounded2
    lime_bags_20kg: int


class PlasterLayerResult(BaseModel):
    name: str
    area_m2: float
    thickness_mm: float  # with the leveling
    leveling_mm: float = 0.0
    loss_pct: float
    mix: MortarMix
    volume_m3: Rounded4
    cement_kg: Rounded2
    sand_m3: Rounded4
    lime_kg: Rounded2
    water_liters: Rounded2 = 0.0  # estimated only for the contrapiso, and never bought


class PlasterResult(BaseModel):
    loss_pct: float  # of the module; the contrapiso may have its own
    layers: list[PlasterLayerResult]
    total_volume_m3: Rounded4
    cement_kg: Rounded2
    cement_bags_50kg: int
    sand_m3: Rounded3
    lime_kg: Rounded2
    lime_bags_20kg: int


class TilingResult(BaseModel):
    laying_pattern: LayingPattern
    loss_pct: float
    floor_area_m2: float
    wall_area_m2: Rounded2
    net_area_m2: Rounded2
    area_with_loss_m2: Rounded2
    floor_area_with_loss_m2: Rounded2
    wall_area_with_loss_m2: Rounded2
    box_area_m2: float  # floor
    wall_box_area_m2: float
    boxes_count: int  # floor + walls, without the reserve
    floor_boxes_count: int
    wall_boxes_count: int
    floor_reserve_boxes: int
    wall_reserve_boxes: int
    adhesive_type: AdhesiveType
    adhesive_kg: Rounded2
    adhesive_bags_20kg: int
    grout_kg: Rounded2


class PaintingResult(BaseModel):
    loss_pct: float
    paintable_area_m2: float
    coats: int
    sealer_liters: Rounded2
    sealer_cans_18l: int
    sealer_gallons_3_6l: int
    putty_type: PuttyType
    putty_kg: Rounded2
    putty_pails_25kg: int
    paint_liters: Rounded2
    paint_cans_18l: int
    paint_gallons_3_6l: int
    paint_packaging: str  # PT-BR text ready for display, e.g. "7 latas de 18 L"


class BaseboardResult(BaseModel):
    unit: Literal["BARRA", "METRO"]
    height_cm: float
    bar_length_m: float
    loss_pct: float
    perimeter_m: float
    doors_width_m: Rounded3
    doors_source: DoorsSource
    net_length_m: Rounded3
    length_m: Rounded3  # with loss
    bars_count: int | None  # rounded up for this room alone; None when sold by the meter


class FinishPiece(BaseModel):
    label: str
    opening_m: float
    length_m: float  # with both sides
    quantity: int


class PiecesResult(BaseModel):
    """Thresholds or window sills."""

    unit: PieceUnit
    depth_cm: float
    loss_pct: float
    side_m: float
    pieces: list[FinishPiece]
    quantity: int  # before loss
    length_m: Rounded3  # with loss


class FinishesResult(BaseModel):
    baseboard: BaseboardResult | None = None
    threshold: PiecesResult | None = None
    sill: PiecesResult | None = None


class ReinforcementResult(BaseModel):
    """Tela de reforço: areas before loss, and the demand with it."""

    width_m: float
    strip_area_m2: Rounded3
    extra_area_m2: float
    loss_pct: float
    demand_m2: Rounded3
    roll_area_m2: float
    rolls_count: int  # rounded up for this room alone


class WaterproofingResult(BaseModel):
    system: WaterproofingSystem
    floor_area_m2: float
    perimeter_m: float
    doors_width_m: Rounded3
    doors_source: DoorsSource
    upturn_height_m: float  # 0 without it
    upturn_area_m2: Rounded3
    extra_area_m2: float
    area_m2: Rounded3
    consumption_per_m2: float  # for the sheets, 1 + overlap
    loss_pct: float
    demand: Rounded3  # with loss, in `demand_unit`
    demand_unit: Literal["kg", "m²"]
    package_size: float
    packages_count: int  # rounded up for this room alone
    primer_l_m2: float
    primer_liters: Rounded2
    protection: PlasterLayerResult | None = None
    reinforcement: ReinforcementResult | None = None


class DrywallCeilingResult(BaseModel):
    """Demands with loss. The counts are rounded up for this room alone."""

    board_type: BoardType
    board_size: BoardSize
    perimeter_profile: PerimeterProfile
    ceiling_area_m2: float
    perimeter_m: float
    loss_pct: float
    boards_m2: Rounded3
    boards_count: int
    perimeter_length_m: Rounded3
    perimeter_bar_m: float
    perimeter_bars_count: int
    f530_m: Rounded3
    f530_bar_m: float
    f530_bars_count: int
    hangers: Rounded3
    hangers_count: int
    screws: Rounded3
    screws_count: int
    tape_m: Rounded3  # 0 without the finishing, as the compound
    compound_kg: Rounded3
    # 0 with the accessory off
    joiners: Rounded3 = 0.0
    metal_screws: Rounded3 = 0.0
    anchors: Rounded3 = 0.0
    insulation_m2: Rounded3 = 0.0


class DrywallWallResult(BaseModel):
    """Demands with loss, for both faces. The counts are rounded up for this room alone."""

    source: Literal["SUPERFICIE", "MANUAL"]
    board_type: BoardType
    board_size: BoardSize
    boards_per_face: int
    stud_spacing_cm: float
    profile_mm: str
    profile_bar_m: float
    length_m: float
    height_m: float
    area_m2: Rounded3  # one face, without the openings
    loss_pct: float
    boards_m2: Rounded3
    boards_count: int
    guides_m: Rounded3
    guides_bars_count: int
    studs_count: int  # pieces of the height of the wall, before loss
    studs_m: Rounded3
    studs_bars_count: int
    screws: Rounded3  # GN25
    long_screws: Rounded3  # GN35, only with two boards on each face
    metal_screws: Rounded3
    tape_m: Rounded3  # 0 without the finishing, as the compound
    compound_kg: Rounded3
    insulation_m2: Rounded3  # 0 without it


class RoomCalculationSummary(BaseModel):
    geometry: RoomGeometryResult
    masonry: MasonryResult | None = None
    plaster: PlasterResult | None = None
    tiling: TilingResult | None = None
    painting: PaintingResult | None = None
    finishes: FinishesResult | None = None
    waterproofing: WaterproofingResult | None = None
    drywall_ceiling: DrywallCeilingResult | None = None
    drywall_wall: DrywallWallResult | None = None


class CalculationTerm(BaseModel):
    """One `base x consumption` product, e.g. the walls of a room or a single mortar layer."""

    label: str
    base_type: BaseType = "area"
    base_quantity: float
    base_unit: str
    consumption: float
    consumption_unit: str
    expression: str  # PT-BR text, e.g. "46,00 m² × 25 un/m²"


class CalculationPart(BaseModel):
    """Slice of a parcel shown apart, such as the contrapiso among the mortars of a room."""

    label: str
    loss_pct: float
    subtotal: float
    formula: str


class CalculationParcel(BaseModel):
    """Share of one room, or of another source, in an item: sum of the terms, plus its own loss."""

    room_id: str | None  # None: the demand does not come from a room
    room_name: str  # or the name of the other source
    terms: list[CalculationTerm]
    loss_pct: float  # with parts, each one has its own
    net_quantity: float  # before loss
    subtotal: float  # with loss, before the final rounding
    unit: str
    formula: str
    parts: list[CalculationPart] = []  # add up to the subtotal; empty when there is nothing to split
    reserve_boxes: int = 0  # whole boxes of tiles on top of the subtotal
    water_liters: Rounded2 = 0.0  # estimate for the mortar, not part of the demand
    sand_bulking_pct: float | None = None  # only in the sand of the concrete, already in the terms
    is_partition: bool = False


class ItemCalculation(BaseModel):
    net_quantity: float  # whole project, before loss
    unrounded_quantity: float  # whole project, with loss: the sum of the parcels' subtotals
    unit: str  # unit of the demand (kg, m²...), which may differ from the purchase unit
    rounding: str
    reserve: str | None = None  # calculated boxes + reserve = total; None without a reserve
    water_note: str | None = None  # PT-BR estimate of the water; None when there is none
    sand_note: str | None = None  # PT-BR, only for the sand of the concrete: the bulking in use, or its absence
    estimate_note: str | None = None  # PT-BR, only for what goes into the drywall walls
    parcels: list[CalculationParcel]


class ShoppingListItem(BaseModel):
    item_key: str | None = None  # stable identity, used by the purchases
    category: str
    material: str
    specification: str
    quantity: float
    unit: str
    packaging_note: str | None = None
    package_quantity: float | None = None  # what the packages hold, when it is more than `quantity`
    stage: ConstructionStage | None = None
    calculation: ItemCalculation | None = None


class ShoppingListCategoryGroup(BaseModel):
    category: str
    items: list[ShoppingListItem]


class ShoppingListStage(BaseModel):
    """A stage present in the project, with what the screen needs to show it alone."""

    stage: ConstructionStage
    item_count: int
    cement_hint: str | None = None  # the other stages that also use cement
    whatsapp_text: str | None = None


class ShoppingListResponse(BaseModel):
    project_id: str
    project_name: str
    loss_override_pct: float | None = None
    room_count: int
    total_floor_area_m2: float
    total_wall_area_m2: float
    categories: list[ShoppingListCategoryGroup]
    items: list[ShoppingListItem]
    stage: ConstructionStage | None = None  # filter applied to categories, items and texts
    stages: list[ShoppingListStage] = []  # every stage of the project, whatever the filter
    cement_note: str | None = None  # whole-project total, when more than one stage uses cement
    structural_note: str | None = None  # warning shown wherever the list has concrete
    roof_note: str | None = None  # the same, for the roof
    whatsapp_text: str | None = None  # ready to paste; None when the list is empty
