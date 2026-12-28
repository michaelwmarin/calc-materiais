"""Account creation and password changes shared by the API routes and the CLI."""

from datetime import UTC, datetime

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.reset_token import PasswordResetToken
from app.models.user import User


class EmailAlreadyRegisteredError(Exception):
    """Raised when the normalized e-mail already belongs to another account."""


def normalize_email(email: str) -> str:
    return email.strip().lower()


def set_user_password(db: Session, user: User, new_password: str) -> None:
    """Replace the password and invalidate the sessions and reset links issued before the commit."""
    user.hashed_password = hash_password(new_password)
    # Incremented in SQL so concurrent changes never reuse a version
    user.token_version = User.token_version + 1
    db.execute(
        update(PasswordResetToken)
        .where(PasswordResetToken.user_id == user.id, PasswordResetToken.used_at.is_(None))
        .values(used_at=datetime.now(UTC))
        .execution_options(synchronize_session=False)
    )


def create_user_account(
    db: Session,
    *,
    email: str,
    full_name: str,
    password: str,
    role: str = "user",
    is_active: bool = True,
    terms_version: str | None = None,
) -> User:
    """Create the account; `terms_version` is given only when its owner has just accepted the terms."""
    normalized = normalize_email(email)
    if db.scalar(select(User).where(User.email == normalized)):
        raise EmailAlreadyRegisteredError
    user = User(
        email=normalized,
        full_name=full_name.strip(),
        hashed_password=hash_password(password),
        role=role,
        is_active=is_active,
        terms_accepted_at=datetime.now(UTC) if terms_version else None,
        terms_version=terms_version,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:  # concurrent request with the same e-mail
        db.rollback()
        raise EmailAlreadyRegisteredError from exc
    db.refresh(user)
    return user
