"""Encrypt stored secrets and add the session token version.

The SMTP password lives inside the JSON column system_settings.value, which has no
length limit, so only users.totp_secret has to be widened.

Revision ID: 0002_secrets_token_version
Revises: 0001_initial_schema
Create Date: 2026-12-23
"""

from collections.abc import Callable
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

from app.core.crypto import decrypt_secret, encrypt_secret, is_encrypted

revision: str = "0002_secrets_token_version"
down_revision: Union[str, None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

SMTP_SETTING_KEY = "smtp_config"

users = sa.table("users", sa.column("id", sa.String), sa.column("totp_secret", sa.Text))
system_settings = sa.table(
    "system_settings", sa.column("key", sa.String), sa.column("value", sa.JSON)
)


def _encrypt_if_plain(value: str) -> str:
    return value if is_encrypted(value) else encrypt_secret(value)


def _convert_secrets(convert: Callable[[str], str]) -> None:
    conn = op.get_bind()
    rows = conn.execute(
        sa.select(users.c.id, users.c.totp_secret).where(users.c.totp_secret.is_not(None))
    ).all()
    for user_id, secret in rows:
        if secret:
            conn.execute(
                users.update().where(users.c.id == user_id).values(totp_secret=convert(secret))
            )

    is_smtp = system_settings.c.key == SMTP_SETTING_KEY
    config = conn.execute(sa.select(system_settings.c.value).where(is_smtp)).scalar_one_or_none()
    if isinstance(config, dict) and config.get("password"):
        updated = {**config, "password": convert(config["password"])}
        conn.execute(system_settings.update().where(is_smtp).values(value=updated))


def upgrade() -> None:
    with op.batch_alter_table("users") as batch:
        batch.add_column(sa.Column("token_version", sa.Integer(), nullable=False, server_default="0"))
        batch.alter_column(
            "totp_secret",
            existing_type=sa.String(length=64),
            type_=sa.Text(),
            existing_nullable=True,
        )
    _convert_secrets(_encrypt_if_plain)


def downgrade() -> None:
    _convert_secrets(decrypt_secret)
    with op.batch_alter_table("users") as batch:
        batch.alter_column(
            "totp_secret",
            existing_type=sa.Text(),
            type_=sa.String(length=64),
            existing_nullable=True,
        )
        batch.drop_column("token_version")
