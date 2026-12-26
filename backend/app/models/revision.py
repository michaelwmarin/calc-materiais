"""Revisions of a project: its measures and its materials, frozen when each one was saved.

`Project` has no relationship to this table: deleting it relies on ON DELETE CASCADE, so the rest of the
application keeps working before the 0008 migration.
"""

from datetime import UTC, datetime
from typing import Any
import uuid

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base

REVISION_NOTE_MAX = 120


def _utcnow() -> datetime:
    return datetime.now(UTC)


class ProjectRevision(Base):
    __tablename__ = "project_revisions"
    # Two simultaneous saves get the same number, and only one of them is accepted
    __table_args__ = (
        UniqueConstraint("project_id", "revision_number", name="uq_project_revisions_project_number"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    revision_number: Mapped[int] = mapped_column(Integer, nullable=False)
    note: Mapped[str | None] = mapped_column(String(REVISION_NOTE_MAX), nullable=True)
    # The loss applied to everything, when there was one; None: the loss of each room and element
    global_loss_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    # Contents: app/services/revisions.py. Never rewritten, and read only when asked for
    inputs_snapshot: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, deferred=True)
    materials_snapshot: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, deferred=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
