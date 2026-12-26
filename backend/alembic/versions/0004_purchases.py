"""Add the purchase tables: frozen budget and purchase entries.

Only creates new tables: existing data is not touched.

Revision ID: 0004_purchases
Revises: 0003_audit_events
Create Date: 2026-12-25
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa

revision: str = "0004_purchases"
down_revision: str | None = "0003_audit_events"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "purchase_plans",
        sa.Column(
            "project_id",
            sa.String(length=36),
            sa.ForeignKey("projects.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("budgeted_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "purchase_items",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "project_id",
            sa.String(length=36),
            sa.ForeignKey("purchase_plans.project_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("item_key", sa.String(length=120), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("stage", sa.String(length=32), nullable=False),
        sa.Column("material", sa.String(length=160), nullable=False),
        sa.Column("specification", sa.String(length=255), nullable=False),
        sa.Column("unit", sa.String(length=32), nullable=False),
        sa.Column("packaging_note", sa.String(length=160), nullable=True),
        sa.Column("budgeted_quantity", sa.Numeric(14, 3), nullable=False),
        sa.Column("planned_unit_price", sa.Numeric(14, 4), nullable=True),
        sa.Column("checked", sa.Boolean(), nullable=False),
        sa.UniqueConstraint("project_id", "item_key", name="uq_purchase_items_project_item"),
        sa.CheckConstraint("budgeted_quantity >= 0", name="ck_purchase_items_quantity"),
        sa.CheckConstraint("planned_unit_price >= 0", name="ck_purchase_items_price"),
    )
    op.create_index("ix_purchase_items_project_id", "purchase_items", ["project_id"])
    op.create_table(
        "purchase_entries",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "project_id",
            sa.String(length=36),
            sa.ForeignKey("projects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("item_key", sa.String(length=120), nullable=False),
        sa.Column("quantity", sa.Numeric(14, 3), nullable=False),
        sa.Column("unit_price", sa.Numeric(14, 4), nullable=True),
        sa.Column("total_paid", sa.Numeric(14, 2), nullable=True),
        sa.Column("purchased_on", sa.Date(), nullable=False),
        sa.Column("supplier", sa.String(length=120), nullable=True),
        sa.Column("note", sa.String(length=255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["project_id", "item_key"],
            ["purchase_items.project_id", "purchase_items.item_key"],
            name="fk_purchase_entries_item",
        ),
        sa.CheckConstraint("quantity > 0", name="ck_purchase_entries_quantity"),
        sa.CheckConstraint("unit_price >= 0", name="ck_purchase_entries_price"),
        sa.CheckConstraint("total_paid >= 0", name="ck_purchase_entries_total"),
    )
    op.create_index("ix_purchase_entries_project_id", "purchase_entries", ["project_id"])
    op.create_index("ix_purchase_entries_project_item", "purchase_entries", ["project_id", "item_key"])


def downgrade() -> None:
    op.drop_table("purchase_entries")
    op.drop_table("purchase_items")
    op.drop_table("purchase_plans")
