"""Purchases of a project: the frozen budget and what was actually bought.

`Project` has no relationship to these tables: deleting it relies on ON DELETE CASCADE, so the rest of
the application keeps working before the 0004 migration.
"""

from datetime import date, datetime, timezone
from decimal import Decimal
import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base

ITEM_KEY_MAX = 120
SUPPLIER_MAX = 120
NOTE_MAX = 255

QUANTITY = Numeric(14, 3)
UNIT_PRICE = Numeric(14, 4)
MONEY = Numeric(14, 2)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class PurchasePlan(Base):
    """Exists once the purchases of a project start."""

    __tablename__ = "purchase_plans"

    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("projects.id", ondelete="CASCADE"), primary_key=True
    )
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    # When the budget was last copied from the calculation
    budgeted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class PurchaseItem(Base):
    """Budgeted material, copied from the shopping list. A zero quantity left the calculation."""

    __tablename__ = "purchase_items"
    __table_args__ = (
        UniqueConstraint("project_id", "item_key", name="uq_purchase_items_project_item"),
        Index("ix_purchase_items_project_id", "project_id"),
        CheckConstraint("budgeted_quantity >= 0", name="ck_purchase_items_quantity"),
        CheckConstraint("planned_unit_price >= 0", name="ck_purchase_items_price"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("purchase_plans.project_id", ondelete="CASCADE"), nullable=False
    )
    item_key: Mapped[str] = mapped_column(String(ITEM_KEY_MAX), nullable=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    stage: Mapped[str] = mapped_column(String(32), nullable=False)
    material: Mapped[str] = mapped_column(String(160), nullable=False)
    specification: Mapped[str] = mapped_column(String(255), nullable=False)
    unit: Mapped[str] = mapped_column(String(32), nullable=False)
    packaging_note: Mapped[str | None] = mapped_column(String(160), nullable=True)
    budgeted_quantity: Mapped[Decimal] = mapped_column(QUANTITY, nullable=False)
    planned_unit_price: Mapped[Decimal | None] = mapped_column(UNIT_PRICE, nullable=True)
    # Closed by hand, even if less than the budget was bought
    checked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class PurchaseEntry(Base):
    """One purchase, possibly partial, of a budgeted material."""

    __tablename__ = "purchase_entries"
    __table_args__ = (
        # No ON DELETE: an item with purchases cannot be removed, except along with the project
        ForeignKeyConstraint(
            ["project_id", "item_key"],
            ["purchase_items.project_id", "purchase_items.item_key"],
            name="fk_purchase_entries_item",
        ),
        Index("ix_purchase_entries_project_id", "project_id"),
        Index("ix_purchase_entries_project_item", "project_id", "item_key"),
        CheckConstraint("quantity > 0", name="ck_purchase_entries_quantity"),
        CheckConstraint("unit_price >= 0", name="ck_purchase_entries_price"),
        CheckConstraint("total_paid >= 0", name="ck_purchase_entries_total"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    item_key: Mapped[str] = mapped_column(String(ITEM_KEY_MAX), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(QUANTITY, nullable=False)
    # `total_paid` is what counts; `unit_price` is only kept when it was the value informed
    unit_price: Mapped[Decimal | None] = mapped_column(UNIT_PRICE, nullable=True)
    total_paid: Mapped[Decimal | None] = mapped_column(MONEY, nullable=True)
    purchased_on: Mapped[date] = mapped_column(Date, nullable=False)
    supplier: Mapped[str | None] = mapped_column(String(SUPPLIER_MAX), nullable=True)
    note: Mapped[str | None] = mapped_column(String(NOTE_MAX), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )
