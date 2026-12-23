"""User account creation shared by the admin panel and public registration."""

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.user import User


class EmailAlreadyRegisteredError(Exception):
    """Raised when the normalized e-mail already belongs to another account."""


def normalize_email(email: str) -> str:
    return email.strip().lower()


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
