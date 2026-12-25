"""Security event log (stdout) and client IP resolution."""

import hashlib
import ipaddress
import logging

from fastapi import Request

logger = logging.getLogger("calcmateriais.audit")


def configure_logging() -> None:
    """Send the application loggers to stderr; uvicorn only configures its own."""
    root = logging.getLogger("calcmateriais")
    if not root.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
        root.addHandler(handler)
    root.setLevel(logging.INFO)


def client_ip(request: Request) -> str:
    """Address seen by the nearest proxy.

    Only the last X-Forwarded-For entry is written by our proxy; the previous ones come from the client.
    """
    forwarded = request.headers.getlist("x-forwarded-for")
    candidate = forwarded[-1].rsplit(",", 1)[-1].strip() if forwarded else ""
    if not candidate and request.client:
        candidate = request.client.host
    try:
        return str(ipaddress.ip_address(candidate))
    except ValueError:
        return "unknown"


def email_fingerprint(email: str) -> str:
    """Short hash that correlates attempts without writing the address to the logs."""
    return hashlib.sha256(email.strip().lower().encode("utf-8")).hexdigest()[:16]


def audit(event: str, request: Request, *, level: int = logging.INFO, **fields: object) -> None:
    details = "".join(f" {key}={value}" for key, value in fields.items())
    logger.log(level, "event=%s ip=%s%s", event, client_ip(request), details)
