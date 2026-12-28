"""Record when a user accepted the terms of use, and which version of them.

Both columns stay empty in existing accounts and in those created by an administrator, which keep working.
The previous version of the backend ignores them.

Revision ID: 0009_terms_acceptance
Revises: 0008_project_revisions
Create Date: 2026-12-27
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa

revision: str = "0009_terms_acceptance"
down_revision: str | None = "0008_project_revisions"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("users", sa.Column("terms_accepted_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("users", sa.Column("terms_version", sa.String(length=32), nullable=True))


def downgrade() -> None:
    op.drop_column("users", "terms_version")
    op.drop_column("users", "terms_accepted_at")
