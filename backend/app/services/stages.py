"""Construction stages: the only place that lists them, in the order they are carried out.

A new stage takes one code in `ConstructionStage` (app/schemas/calculation.py), one entry in `STAGES`,
at its place in the construction order, and one entry in frontend/src/lib/stages.ts. It only shows up in
projects that have materials in it.
"""

from dataclasses import dataclass

from app.schemas.calculation import ConstructionStage


@dataclass(frozen=True)
class Stage:
    code: ConstructionStage  # stored in the purchases and used in the API
    label: str  # category in the list, the exports and the templates
    room_field: str | None = None  # room column with the settings of its module
    cement_key: str | None = None  # demand of cement, when the stage has any


STAGES = (
    # Its materials, and those of the roof, come from the elements outside the rooms (app/services/elements.py)
    Stage("CONCRETO", "Concreto e Estrutura", cement_key="concrete_cement"),
    Stage("ALVENARIA", "Alvenaria", "masonry_config", "masonry_cement"),
    Stage("TELHADO", "Telhado e Cobertura"),
    Stage("REVESTIMENTO_BASE", "Revestimento de Base", "plaster_config", "plaster_cement"),
    # The stages without `room_field` are kept in the shared `extras_config`, not exclusive to any of them
    Stage("IMPERMEABILIZACAO", "Impermeabilização", cement_key="protection_cement"),
    Stage("PISOS_AZULEJOS", "Pisos e Azulejos", "tiling_config"),
    Stage("FORRO_DRYWALL", "Forro e Drywall"),  # its dust comes before the baseboards and the painting
    Stage("RODAPES_SOLEIRAS", "Rodapés, Soleiras e Peitoris"),
    Stage("PINTURA", "Pintura", "painting_config"),
)

STAGE_LABELS: dict[ConstructionStage, str] = {stage.code: stage.label for stage in STAGES}
CEMENT_KEYS: dict[ConstructionStage, str] = {s.code: s.cement_key for s in STAGES if s.cement_key}
MODULE_LABELS: dict[str, str] = {s.room_field: s.label for s in STAGES if s.room_field}
