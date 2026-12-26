"""Construction Project (Obra) ORM model."""

from datetime import UTC, datetime
import uuid

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def _utcnow() -> datetime:
    return datetime.now(UTC)


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    owner_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(180), nullable=False)
    usage_type: Mapped[str] = mapped_column(String(32), default="RESIDENCIAL", nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    technical_responsible: Mapped[str | None] = mapped_column(String(180), nullable=True)
    art_rrt_number: Mapped[str | None] = mapped_column(String(80), nullable=True)
    permit_number: Mapped[str | None] = mapped_column(String(80), nullable=True)
    address: Mapped[str | None] = mapped_column(String(255), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    owner = relationship("User", back_populates="projects")
    rooms = relationship(
        "Room",
        back_populates="project",
        cascade="all, delete-orphan",
        order_by="Room.created_at",
    )
    elements = relationship(
        "ProjectElement",
        back_populates="project",
        cascade="all, delete-orphan",
        order_by="ProjectElement.created_at",
    )
