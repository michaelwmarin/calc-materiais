"""Attempt limits enforced by the application, whatever proxy is in front of it."""

from dataclasses import dataclass
import logging

from fastapi import HTTPException, Request, status

from app.core.audit import audit
from app.core.redis import get_session_store


@dataclass(frozen=True)
class Limit:
    name: str
    max_hits: int
    window_seconds: int

    def key(self, subject: str) -> str:
        return f"limit:{self.name}:{subject}"


_QUARTER_HOUR = 15 * 60
_HOUR = 60 * 60

# Failures only. The per-account limit is high so that one address cannot lock someone else out.
LOGIN_IP_ACCOUNT = Limit("login-ip-account", 5, _QUARTER_HOUR)
LOGIN_IP = Limit("login-ip", 30, _QUARTER_HOUR)
LOGIN_ACCOUNT = Limit("login-account", 50, _QUARTER_HOUR)
TWO_FACTOR = Limit("2fa", 5, _QUARTER_HOUR)
PASSWORD_CONFIRM = Limit("password-confirm", 5, _QUARTER_HOUR)
# Every request
REGISTER_IP = Limit("register-ip", 10, _HOUR)
FORGOT_IP = Limit("forgot-ip", 10, _HOUR)
FORGOT_ACCOUNT = Limit("forgot-account", 3, _HOUR)


def record_hit(limit: Limit, subject: str) -> int:
    return get_session_store().increment(limit.key(subject), limit.window_seconds)


def ensure_allowed(request: Request, *checks: tuple[Limit, str]) -> None:
    """Reject the request with 429 when any of the limits is already used up."""
    store = get_session_store()
    for limit, subject in checks:
        if store.get_count(limit.key(subject)) >= limit.max_hits:
            audit("rate_limited", request, level=logging.WARNING, limit=limit.name)
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Muitas tentativas. Aguarde alguns minutos e tente novamente.",
                headers={"Retry-After": str(limit.window_seconds)},
            )


def clear_hits(limit: Limit, subject: str) -> None:
    get_session_store().delete(limit.key(subject))
