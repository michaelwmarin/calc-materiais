"""Add the revisions of a project: frozen copies of its measures and of its list of materials.

Only creates a table: existing projects start without revisions, and their figures do not change.

Revision ID: 0008_project_revisions
Revises: 0007_project_elements
Create Date: 2026-12-26
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa

revision: str = "0008_project_revisions"
down_revision: str | None = "0007_project_elements"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "project_revisions",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "project_id", sa.String(length=36), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("revision_number", sa.Integer(), nullable=False),
        sa.Column("note", sa.String(length=120), nullable=True),
        sa.Column("global_loss_pct", sa.Float(), nullable=True),
        sa.Column("inputs_snapshot", sa.JSON(), nullable=False),
        sa.Column("materials_snapshot", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("project_id", "revision_number", name="uq_project_revisions_project_number"),
    )
    op.create_index("ix_project_revisions_project_id", "project_revisions", ["project_id"])


def downgrade() -> None:
    op.drop_index("ix_project_revisions_project_id", table_name="project_revisions")
    op.drop_table("project_revisions")
