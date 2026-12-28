"""Let an administrator open and close the public sign-up without touching the server.

Only creates a table: `users` and `legal_settings` are not touched, in either direction. The previous version of
the backend ignores it.

Revision ID: 0011_instance_settings
Revises: 0010_legal_settings
Create Date: 2026-12-27
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa

revision: str = "0011_instance_settings"
down_revision: str | None = "0010_legal_settings"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "instance_settings",
        sa.Column("id", sa.Integer(), autoincrement=False, nullable=False),
        sa.Column("public_registration_enabled", sa.Boolean(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by_user_id", sa.String(length=36), nullable=True),
        sa.CheckConstraint("id = 1", name="ck_instance_settings_single_row"),
        sa.ForeignKeyConstraint(["updated_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    op.drop_table("instance_settings")
