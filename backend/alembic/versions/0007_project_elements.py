"""Add the table of the elements outside the rooms: concrete now, the roof next.

Only creates a table: existing projects have no elements, and their figures do not change.

Revision ID: 0007_project_elements
Revises: 0006_room_extras
Create Date: 2026-12-26
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa

revision: str = "0007_project_elements"
down_revision: str | None = "0006_room_extras"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "project_elements",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "project_id", sa.String(length=36), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("element_type", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=140), nullable=False),
        sa.Column("config", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_project_elements_project_id", "project_elements", ["project_id"])


def downgrade() -> None:
    op.drop_index("ix_project_elements_project_id", table_name="project_elements")
    op.drop_table("project_elements")
