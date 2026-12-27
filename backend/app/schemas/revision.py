"""Revisions of a project: saved by hand, listed, compared and deleted, but never edited."""

from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from app.models.revision import REVISION_NOTE_MAX
from app.schemas.calculation import LossPct
from app.schemas.comparison import ComparisonResponse, MaterialItem
from app.schemas.fields import UtcDatetime


def _one_line(text: str) -> str | None:
    """Without control characters or repeated spaces; a blank note is the same as none."""
    return " ".join("".join(c if c.isprintable() else " " for c in text).split()) or None


RevisionNote = Annotated[str, Field(max_length=REVISION_NOTE_MAX), AfterValidator(_one_line)]


class RevisionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    note: RevisionNote | None = None
    # Applied to everything, as in the shopping list. The project does not keep one: None uses each room's own
    global_loss_pct: LossPct | None = None


class RevisionInfo(BaseModel):
    """What identifies a side of a comparison. Only a saved revision has an id, a number and a date."""

    id: str | None = None
    revision_number: int | None = None
    note: str | None = None
    global_loss_pct: float | None = None
    created_at: UtcDatetime | None = None
    room_count: int
    element_count: int
    item_count: int


class RevisionOut(RevisionInfo):
    id: str
    revision_number: int
    created_at: UtcDatetime


class RevisionListOut(BaseModel):
    limit: int
    revisions: list[RevisionOut]  # the newest first


class RestoredParts(BaseModel):
    updated: int  # still there: same id, with the values of the revision
    recreated: int  # deleted after the revision: back with the id they had
    removed: int  # not in the revision


class RevisionRestoreOut(BaseModel):
    revision: RevisionOut
    safety_revision: RevisionOut | None  # the state before; None when there was nothing to keep
    rooms: RestoredParts
    elements: RestoredParts
    unchanged: list[str]  # PT-BR, what a revision never brings back


class SnapshotPart(BaseModel):
    """A room or an element, in one line."""

    id: str
    name: str
    kind: str  # PT-BR, e.g. "Ambiente" or "Concreto"
    measures: str


class RevisionDetailOut(RevisionOut):
    project_name: str
    rooms: list[SnapshotPart]
    elements: list[SnapshotPart]
    materials: list[MaterialItem]


class FieldChange(BaseModel):
    field: str
    a: str
    b: str


class PartChange(SnapshotPart):
    status: Literal["added", "removed", "changed"]
    changes: list[FieldChange] = []  # only when it is on both sides


class RevisionComparisonOut(BaseModel):
    a: RevisionInfo
    b: RevisionInfo
    rooms: list[PartChange]
    elements: list[PartChange]
    materials: ComparisonResponse
