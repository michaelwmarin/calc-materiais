"""Account creation and password changes shared by the API routes and the CLI."""

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.user import User


class EmailAlreadyRegisteredError(Exception):
    """Raised when the normalized e-mail already belongs to another account."""


def normalize_email(email: str) -> str:
    return email.strip().lower()


def set_user_password(user: User, new_password: str) -> None:
    """Replace the password and invalidate every session issued before the commit."""
    user.hashed_password = hash_password(new_password)
    # Incremented in SQL so concurrent changes never reuse a version
    user.token_version = User.token_version + 1


def create_user_account(
    db: Session,
    *,
    email: str,
    full_name: str,
    password: str,
    role: str = "user",
    is_active: bool = True,
) -> User:
    normalized = normalize_email(email)
    if db.scalar(select(User).where(User.email == normalized)):
        raise EmailAlreadyRegisteredError
    user = User(
        email=normalized,
        full_name=full_name.strip(),
        hashed_password=hash_password(password),
        role=role,
        is_active=is_active,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:  # concurrent request with the same e-mail
        db.rollback()
        raise EmailAlreadyRegisteredError from exc
    db.refresh(user)
    return user
