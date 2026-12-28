"""Legal texts and contact in force: what the administrator saved or, field by field, the `LEGAL_*` settings."""

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.legal import LEGAL_SETTINGS_ID, LegalSettings
from app.schemas.legal import LegalDefaults, LegalMetadata, LegalSettingsUpdate, PublicLegal

METADATA_FIELDS = ("operator_name", "contact_email", "contact_url", "document", "version")
BODY_FIELDS = ("terms_body", "privacy_body")


def legal_defaults() -> LegalDefaults:
    """Values of the environment. There is none for the contact link, which only exists in the panel."""
    cfg = get_settings()
    return LegalDefaults(
        operator_name=cfg.legal_operator_name,
        contact_email=cfg.legal_contact_email,
        document=cfg.legal_document,
        version=cfg.legal_version,
    )


def _read(db: Session, fields: tuple[str, ...]) -> dict[str, str]:
    columns = [getattr(LegalSettings, name) for name in fields]
    row = db.execute(select(*columns).where(LegalSettings.id == LEGAL_SETTINGS_ID)).first()
    return {name: (value or "").strip() for name, value in zip(fields, row or [None] * len(fields), strict=True)}


def _resolve(saved: dict[str, str]) -> LegalMetadata:
    fallback = legal_defaults().model_dump()
    return LegalMetadata(**{f"legal_{name}": saved[name] or fallback.get(name, "") for name in METADATA_FIELDS})


def default_metadata() -> LegalMetadata:
    return _resolve(dict.fromkeys(METADATA_FIELDS, ""))


def effective_metadata(db: Session) -> LegalMetadata:
    """Read by every login screen: does not load the texts."""
    return _resolve(_read(db, METADATA_FIELDS))


def public_legal(db: Session) -> PublicLegal:
    """Texts and version from the same read, so that one never goes with the other of a different save."""
    saved = _read(db, METADATA_FIELDS + BODY_FIELDS)
    return PublicLegal(
        **_resolve(saved).model_dump(),
        terms_body=saved["terms_body"] or None,
        privacy_body=saved["privacy_body"] or None,
        has_custom_terms=bool(saved["terms_body"]),
        has_custom_privacy=bool(saved["privacy_body"]),
    )


def _get_for_update(db: Session) -> LegalSettings:
    row = db.get(LegalSettings, LEGAL_SETTINGS_ID, with_for_update=True, populate_existing=True)
    if row is None:
        try:
            with db.begin_nested():
                row = LegalSettings(id=LEGAL_SETTINGS_ID)
                db.add(row)
        except IntegrityError:
            # Another administrator made the first save at the same time
            row = db.get_one(LegalSettings, LEGAL_SETTINGS_ID, with_for_update=True, populate_existing=True)
    return row


def save_legal_settings(db: Session, payload: LegalSettingsUpdate, admin_id: str) -> list[str]:
    """Replace every field and return the names of those that changed."""
    row = _get_for_update(db)
    changed = [name for name, value in payload.model_dump().items() if getattr(row, name) != value]
    if changed:
        for name in changed:
            setattr(row, name, getattr(payload, name))
        row.updated_at = datetime.now(UTC)
        row.updated_by_user_id = admin_id
        db.commit()
    else:
        db.rollback()
    return changed
