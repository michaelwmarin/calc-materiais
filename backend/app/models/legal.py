"""Texts and contact of the public legal pages, edited by an administrator.

A single row (id 1), created on the first save. An empty column means "not customised": see `services/legal.py`
for what is used in its place.
"""

from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base

LEGAL_SETTINGS_ID = 1
OPERATOR_NAME_MAX = 160
CONTACT_EMAIL_MAX = 254
CONTACT_URL_MAX = 500
DOCUMENT_MAX = 40


class LegalSettings(Base):
    __tablename__ = "legal_settings"
    __table_args__ = (CheckConstraint("id = 1", name="ck_legal_settings_single_row"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False, default=LEGAL_SETTINGS_ID)
    operator_name: Mapped[str | None] = mapped_column(String(OPERATOR_NAME_MAX), nullable=True)
    contact_email: Mapped[str | None] = mapped_column(String(CONTACT_EMAIL_MAX), nullable=True)
    contact_url: Mapped[str | None] = mapped_column(String(CONTACT_URL_MAX), nullable=True)
    document: Mapped[str | None] = mapped_column(String(DOCUMENT_MAX), nullable=True)
    # The API accepts up to 32 characters, the size of users.terms_version
    version: Mapped[str | None] = mapped_column(String(40), nullable=True)
    terms_body: Mapped[str | None] = mapped_column(Text, nullable=True)
    privacy_body: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_by_user_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
