"""Audit events and client IP resolution."""

import hashlib
import ipaddress
import logging

from fastapi import Request

from app.core.audit_store import AuditRecord, audit_store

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


def network_of(ip: str) -> str:
    """The whole IPv4, or the IPv6 /64 that a single client controls."""
    try:
        address = ipaddress.ip_address(ip)
    except ValueError:
        return ip
    if address.version == 4:
        return str(address)
    if address.ipv4_mapped:
        return str(address.ipv4_mapped)
    return str(ipaddress.IPv6Network((int(address), 64), strict=False))


def audit(
    event: str,
    request: Request,
    *,
    level: int = logging.INFO,
    label: str | None = None,
    actor_label: str | None = None,
    **fields: object,
) -> None:
    """Record an event in the text log and, through a queue, in the database.

    `fields` go to both. Names and masked addresses (`label` for the resource, `actor_label` for whoever
    is not signed in) go to the database only: the text log carries no personal data besides the IP.
    `admin` is the actor when present, and then `user` is the account acted upon.
    """
    ip = client_ip(request)
    details = "".join(f" {key}={value}" for key, value in fields.items())
    logger.log(level, "event=%s ip=%s%s", event, ip, details)
    try:
        ids = {k: str(fields.pop(k)) for k in ("admin", "user", "project", "room", "element") if fields.get(k)}
        actor = ids.get("admin") or ids.get("user")
        resource = next((k for k in ("room", "element", "project") if k in ids), "user" if "admin" in ids else None)
        if resource in ("room", "element"):
            fields["project_id"] = ids["project"]
        audit_store.enqueue(
            AuditRecord(
                event_type=event,
                ip_address=ip,
                source=actor or network_of(ip),
                actor_user_id=actor,
                actor_label=actor_label,
                resource_type=resource if resource in ids else None,
                resource_id=ids.get(resource or ""),
                resource_label=label,
                details=fields,
            )
        )
    except Exception as exc:  # noqa: BLE001 - auditing never breaks the request
        logger.error("Auditoria não enfileirada (%s): event=%s", type(exc).__name__, event)
