"""Branding shown in the PDF reports of a user: office name, contact and logo.

`User` has no relationship to this table: deleting it relies on ON DELETE CASCADE, so the rest of the
application keeps working before the 0005 migration.
"""

from datetime import datetime, timezone

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, LargeBinary, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base

COMPANY_NAME_MAX = 120
PHONE_MAX = 40
EMAIL_MAX = 160
WEBSITE_MAX = 160
REGISTRATION_MAX = 60


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class UserBranding(Base):
    __tablename__ = "user_branding"
    __table_args__ = (
        CheckConstraint(
            "(logo_bytes IS NULL AND logo_content_type IS NULL AND logo_updated_at IS NULL) OR "
            "(logo_bytes IS NOT NULL AND logo_content_type IS NOT NULL AND logo_updated_at IS NOT NULL)",
            name="ck_user_branding_logo_complete",
        ),
        CheckConstraint(
            "logo_content_type IN ('image/png', 'image/jpeg')", name="ck_user_branding_logo_type"
        ),
    )

    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    company_name: Mapped[str | None] = mapped_column(String(COMPANY_NAME_MAX), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(PHONE_MAX), nullable=True)
    email: Mapped[str | None] = mapped_column(String(EMAIL_MAX), nullable=True)
    website: Mapped[str | None] = mapped_column(String(WEBSITE_MAX), nullable=True)
    # Professional registration (CREA, CAU, CNPJ); ART/RRT belong to each project
    registration: Mapped[str | None] = mapped_column(String(REGISTRATION_MAX), nullable=True)
    # Always the image rewritten by process_logo(), never the uploaded bytes. Read only when asked for
    logo_bytes: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True, deferred=True)
    logo_content_type: Mapped[str | None] = mapped_column(String(32), nullable=True)
    logo_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )
