"""Switches in force: what the administrator chose in the panel or, when nothing was chosen, the environment."""

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.instance import INSTANCE_SETTINGS_ID, InstanceSettings
from app.schemas.instance import RegistrationSettingsOut
from app.services.singleton import get_singleton_for_update


def registration_settings(db: Session) -> RegistrationSettingsOut:
    # Columns, not the entity: always what is in the database, never a copy kept by the session
    row = db.execute(
        select(InstanceSettings.public_registration_enabled, InstanceSettings.updated_at).where(
            InstanceSettings.id == INSTANCE_SETTINGS_ID
        )
    ).first()
    saved, updated_at = row or (None, None)
    default = get_settings().allow_public_registration
    return RegistrationSettingsOut(
        effective=default if saved is None else saved,
        saved=saved,
        server_default=default,
        updated_at=updated_at,
    )


def is_public_registration_enabled(db: Session) -> bool:
    return registration_settings(db).effective


def save_registration(db: Session, enabled: bool | None, admin_id: str) -> bool:
    """Save the choice and tell whether it changed."""
    row = get_singleton_for_update(db, InstanceSettings, INSTANCE_SETTINGS_ID)
    if row.public_registration_enabled is enabled:
        db.rollback()
        return False
    row.public_registration_enabled = enabled
    row.updated_at = datetime.now(UTC)
    row.updated_by_user_id = admin_id
    db.commit()
    return True
