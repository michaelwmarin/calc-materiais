"""Room / Surface (Cômodo/Superfície) ORM model."""

from datetime import UTC, datetime
from typing import Any
import uuid

from sqlalchemy import JSON, DateTime, Float, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def _utcnow() -> datetime:
    return datetime.now(UTC)


class Room(Base):
    __tablename__ = "rooms"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(140), nullable=False)
    surface_type: Mapped[str] = mapped_column(String(24), default="AMBIENTE", nullable=False)
    width_m: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    length_m: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    ceiling_height_m: Mapped[float] = mapped_column(Float, nullable=False, default=2.7)
    openings_area_m2: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)

    masonry_config: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    plaster_config: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    tiling_config: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    painting_config: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    # Openings, finishes and the coming modules (ExtrasConfig): one column for all of them
    extras_config: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    project = relationship("Project", back_populates="rooms")
