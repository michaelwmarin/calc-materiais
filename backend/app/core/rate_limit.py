"""Attempt limits enforced by the application, whatever proxy is in front of it."""

from dataclasses import dataclass
import logging

from fastapi import HTTPException, Request, status

from app.core.audit import audit, client_ip, email_fingerprint, network_of
from app.core.redis import StoreUnavailableError, get_session_store

logger = logging.getLogger("calcmateriais.security")


@dataclass(frozen=True)
class Limit:
    name: str
    max_hits: int
    window_seconds: int

    def key(self, subject: str) -> str:
        return f"limit:{self.name}:{subject}"


_QUARTER_HOUR = 15 * 60
_HOUR = 60 * 60

# Failures only. The per-account limit is high, and does not apply to networks where the account has
# signed in, so that failing on purpose does not lock the owner out.
LOGIN_IP_ACCOUNT = Limit("login-ip-account", 5, _QUARTER_HOUR)
LOGIN_IP = Limit("login-ip", 30, _QUARTER_HOUR)
LOGIN_ACCOUNT = Limit("login-account", 50, _QUARTER_HOUR)
TWO_FACTOR = Limit("2fa", 5, _QUARTER_HOUR)
PASSWORD_CONFIRM = Limit("password-confirm", 5, _QUARTER_HOUR)
# Every request
REGISTER_IP = Limit("register-ip", 10, _HOUR)
FORGOT_IP = Limit("forgot-ip", 10, _HOUR)
FORGOT_ACCOUNT = Limit("forgot-account", 3, _HOUR)
PUBLIC_CALCULATOR = Limit("public-calculator", 60, 10 * 60)

_KNOWN_NETWORK_SECONDS = 30 * 24 * _HOUR


def client_network(request: Request) -> str:
    """Address used in the limits: the whole IPv4, or the IPv6 /64 that a single client controls."""
    return network_of(client_ip(request))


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


def consume(limit: Limit, subject: str, message: str) -> None:
    """Count the request and reject it with 429 above the limit, telling how long is left.

    For routes open to visitors: one step in Redis, so that simultaneous requests cannot slip through, and no
    audit event, which would let anyone write to the database.
    """
    hits = record_hit(limit, subject)
    if hits <= limit.max_hits:
        return
    if hits == limit.max_hits + 1:  # once per window
        logger.warning("Limite %s atingido por %s.", limit.name, subject)
    wait = get_session_store().seconds_left(limit.key(subject))
    raise HTTPException(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=message, headers={"Retry-After": str(wait)}
    )


def clear_hits(limit: Limit, subject: str) -> None:
    get_session_store().delete(limit.key(subject))


def _known_network_key(request: Request, email: str) -> str:
    return f"known-network:{client_network(request)}:{email_fingerprint(email)}"


def is_known_network(request: Request, email: str) -> bool:
    return get_session_store().get_count(_known_network_key(request, email)) > 0


def remember_network(request: Request, email: str) -> None:
    """Call only after a complete sign-in, including 2FA."""
    try:
        get_session_store().mark(_known_network_key(request, email), _KNOWN_NETWORK_SECONDS)
    except StoreUnavailableError:
        logger.warning("Rede do login não registrada.")


def clear_login_failures(email: str) -> None:
    """Unlock the account after its password is replaced, which is already saved at this point."""
    try:
        clear_hits(LOGIN_ACCOUNT, email_fingerprint(email))
    except StoreUnavailableError:
        logger.warning("Contagem de falhas da conta não zerada.")
