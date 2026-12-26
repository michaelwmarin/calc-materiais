"""Add the generic JSON column of the rooms: openings list, linear finishes and the coming modules.

Only adds a nullable column: existing rooms keep NULL, which means none of it is in use.

Revision ID: 0006_room_extras
Revises: 0005_user_branding
Create Date: 2026-12-26
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa

revision: str = "0006_room_extras"
down_revision: str | None = "0005_user_branding"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("rooms", sa.Column("extras_config", sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("rooms", "extras_config")
