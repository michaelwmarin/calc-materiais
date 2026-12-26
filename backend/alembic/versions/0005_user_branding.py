"""Add the user branding table: office name, contact and logo of the PDF reports.

Only creates a new table: existing data is not touched.

Revision ID: 0005_user_branding
Revises: 0004_purchases
Create Date: 2026-12-25
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa

revision: str = "0005_user_branding"
down_revision: str | None = "0004_purchases"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "user_branding",
        sa.Column(
            "user_id", sa.String(length=36), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
        ),
        sa.Column("company_name", sa.String(length=120), nullable=True),
        sa.Column("phone", sa.String(length=40), nullable=True),
        sa.Column("email", sa.String(length=160), nullable=True),
        sa.Column("website", sa.String(length=160), nullable=True),
        sa.Column("registration", sa.String(length=60), nullable=True),
        sa.Column("logo_bytes", sa.LargeBinary(), nullable=True),
        sa.Column("logo_content_type", sa.String(length=32), nullable=True),
        sa.Column("logo_updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "(logo_bytes IS NULL AND logo_content_type IS NULL AND logo_updated_at IS NULL) OR "
            "(logo_bytes IS NOT NULL AND logo_content_type IS NOT NULL AND logo_updated_at IS NOT NULL)",
            name="ck_user_branding_logo_complete",
        ),
        sa.CheckConstraint(
            "logo_content_type IN ('image/png', 'image/jpeg')", name="ck_user_branding_logo_type"
        ),
    )


def downgrade() -> None:
    op.drop_table("user_branding")
