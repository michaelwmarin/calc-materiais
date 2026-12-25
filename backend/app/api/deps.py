"""FastAPI authentication and authorization dependencies."""

import logging
from typing import Optional
from fastapi import Cookie, Depends, Header, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.audit import audit
from app.core.config import get_settings
from app.core.database import get_db
from app.core.redis import get_session_store
from app.core.security import create_jwt_token, decode_jwt_token
from app.models.user import User


def _extract_token(
    authorization: Optional[str] = Header(default=None),
    cookie_token: Optional[str] = Cookie(default=None, alias="calcmateriais_session"),
) -> str | None:
    if authorization and authorization.lower().startswith("bearer "):
        return authorization[7:].strip()
    if cookie_token:
        return cookie_token
    return None


def get_current_token_payload(
    authorization: Optional[str] = Header(default=None),
    cookie_token: Optional[str] = Cookie(default=None, alias="calcmateriais_session"),
) -> dict:
    token = _extract_token(authorization=authorization, cookie_token=cookie_token)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Autenticação necessária.",
        )
    payload = decode_jwt_token(token, expected_purpose="access")
    if not payload or not payload.get("sub") or not payload.get("jti"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Sessão inválida ou expirada.",
        )
    if get_session_store().is_revoked(str(payload["jti"])):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Sessão encerrada.",
        )
    return payload


def get_current_user(
    payload: dict = Depends(get_current_token_payload),
    db: Session = Depends(get_db),
) -> User:
    user = db.get(User, str(payload["sub"]))
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuário inativo ou não encontrado.",
        )
    if not is_token_current(payload, user):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Sessão encerrada. Entre novamente.",
        )
    return user


def is_token_current(payload: dict, user: User) -> bool:
    """Whether the token was issued after the user's last password change."""
    return payload.get("tv") == user.token_version


def require_admin(request: Request, current_user: User = Depends(get_current_user)) -> User:
    if current_user.role != "admin":
        audit("admin_denied", request, level=logging.WARNING, user=current_user.id)
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acesso restrito a administradores.",
        )
    return current_user


def set_auth_cookie(response, token: str, max_age: int) -> None:
    settings = get_settings()
    response.set_cookie(
        key=settings.cookie_name,
        value=token,
        max_age=max_age,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
        path=settings.cookie_path,
    )


def start_session(response, user: User) -> str:
    """Issue an access token for the user, set it as the session cookie, and return it."""
    token, _, max_age = create_jwt_token(
        subject=user.id,
        purpose="access",
        extra={"role": user.role, "tv": user.token_version},
    )
    set_auth_cookie(response, token, max_age=max_age)
    return token


def clear_auth_cookie(response) -> None:
    settings = get_settings()
    response.delete_cookie(
        key=settings.cookie_name,
        path=settings.cookie_path,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
    )
