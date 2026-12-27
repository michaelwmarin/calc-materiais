"""Audit events in the database: queue, flood protection and retention.

Requests only put the event in a bounded queue. A single thread writes it with its own session, so
that a slow or failing database never delays the request nor touches its transaction.
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
import logging
import queue
import re
import threading
import time
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.core.redis import SessionStore, StoreUnavailableError, get_session_store
from app.models.audit_event import AuditEvent
from app.models.user import User

logger = logging.getLogger("calcmateriais.audit")

RETENTION_DAYS = 90
PURGE_BATCH = 1000
PURGE_INTERVAL_SECONDS = 6 * 60 * 60
PURGE_RETRY_SECONDS = 10 * 60
QUEUE_SIZE = 2000

_HOUR = 60 * 60
_DAY = 24 * _HOUR
_REDIS_RETRY_SECONDS = 60
# Past a limit, only these excess counts leave a summary row
_SUMMARY_AT = frozenset({1, 10, 100, 1_000, 10_000, 100_000, 1_000_000})

_MAX_TEXT = 120
_MAX_DETAILS = 10
_SENSITIVE_KEY = re.compile(
    r"account|passw|senha|secret|segredo|token|hash|totp|otp|code|codigo|cookie|authorization|credential|key",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class EventRule:
    status: str = "success"
    # Rows per source and hour; None keeps every event
    per_source_hour: int | None = None
    # Rows per day adding up every source, for events that anyone can trigger
    per_day: int | None = None


_EXTERNAL = {"per_source_hour": 20, "per_day": 1000}
_ACTIVITY = EventRule(per_source_hour=300)

EVENT_RULES: dict[str, EventRule] = {
    # Can be triggered at will from outside
    "login_failed": EventRule("failure", **_EXTERNAL),
    "2fa_failed": EventRule("failure", **_EXTERNAL),
    "password_confirm_failed": EventRule("failure", **_EXTERNAL),
    "rate_limited": EventRule("blocked", **_EXTERNAL),
    "admin_denied": EventRule("blocked", **_EXTERNAL),
    "cross_site_blocked": EventRule("blocked", **_EXTERNAL),
    "password_reset_requested": EventRule(**_EXTERNAL),
    # Daily use by signed-in users: the source is the account
    "login_succeeded": _ACTIVITY,
    "logout": _ACTIVITY,
    "project_created": _ACTIVITY,
    "project_updated": _ACTIVITY,
    "project_duplicated": _ACTIVITY,
    "project_deleted": _ACTIVITY,
    "room_created": _ACTIVITY,
    "room_updated": _ACTIVITY,
    "room_deleted": _ACTIVITY,
    "element_created": _ACTIVITY,
    "element_updated": _ACTIVITY,
    "element_deleted": _ACTIVITY,
    "export_csv": _ACTIVITY,
    "export_pdf": _ACTIVITY,
    "purchase_plan_started": _ACTIVITY,
    "purchase_plan_updated": _ACTIVITY,
    "purchase_created": _ACTIVITY,
    "purchase_updated": _ACTIVITY,
    "purchase_deleted": _ACTIVITY,
    "revision_created": _ACTIVITY,
    "revision_deleted": _ACTIVITY,
    "revision_restored": _ACTIVITY,
    "branding_updated": _ACTIVITY,
    "branding_logo_updated": _ACTIVITY,
    "branding_logo_removed": _ACTIVITY,
}
# Accounts and settings: rare and always kept
_DEFAULT_RULE = EventRule()


@dataclass(frozen=True)
class AuditRecord:
    event_type: str
    ip_address: str
    # Network or account used in the flood limits
    source: str
    actor_user_id: str | None = None
    actor_label: str | None = None
    resource_type: str | None = None
    resource_id: str | None = None
    resource_label: str | None = None
    details: dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))


def clean_text(value: object) -> str:
    text = "".join(c if c.isprintable() else " " for c in str(value))
    return text if len(text) <= _MAX_TEXT else text[: _MAX_TEXT - 1] + "…"


def clean_details(details: dict[str, Any]) -> dict[str, Any] | None:
    """Keep a few short scalar values, never credentials nor account fingerprints."""
    cleaned: dict[str, Any] = {}
    for key, value in details.items():
        if len(cleaned) == _MAX_DETAILS:
            break
        if value is None or _SENSITIVE_KEY.search(key):
            continue
        if isinstance(value, bool | int | float):
            cleaned[key] = value
        elif isinstance(value, str):
            cleaned[key] = clean_text(value)
    return cleaned or None


def mask_email(email: str) -> str | None:
    """`ana@example.com` -> `a***@example.com`; None for anything that is not an address."""
    local, at, domain = email.strip().lower().rpartition("@")
    return clean_text(f"{local[0]}***@{domain}") if at and local and domain else None


def purge_expired(session_factory: Callable[[], Session], now: datetime | None = None) -> int:
    """Delete events past the retention, in batches so that the table is never locked for long."""
    limit = (now or datetime.now(UTC)) - timedelta(days=RETENTION_DAYS)
    expired = select(AuditEvent.id).where(AuditEvent.created_at < limit).limit(PURGE_BATCH)
    removed = 0
    while True:
        with session_factory() as db:
            result = db.execute(
                delete(AuditEvent)
                .where(AuditEvent.id.in_(expired.scalar_subquery()))
                .execution_options(synchronize_session=False)
            )
            db.commit()
        removed += result.rowcount
        if result.rowcount < PURGE_BATCH:
            return removed


class AuditStore:
    def __init__(self, session_factory: Callable[[], Session] = SessionLocal) -> None:
        self.session_factory = session_factory
        self._queue: queue.Queue[AuditRecord | None] = queue.Queue(maxsize=QUEUE_SIZE)
        self._fallback = SessionStore("memory://")
        self._redis_retry_at = 0.0
        self._next_purge = 0.0
        self._stopping = threading.Event()
        self._thread: threading.Thread | None = None

    # --- Called by requests -------------------------------------------------------------

    def enqueue(self, record: AuditRecord) -> None:
        """Never blocks. Under pressure, half of the queue is kept for events not made from outside."""
        rule = EVENT_RULES.get(record.event_type, _DEFAULT_RULE)
        if rule.per_day is not None and self._queue.qsize() >= QUEUE_SIZE // 2:
            return
        try:
            self._queue.put_nowait(record)
        except queue.Full:
            logger.error("Fila da auditoria cheia: event=%s só no log.", record.event_type)

    # --- Writer thread ------------------------------------------------------------------

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stopping.clear()
        self._thread = threading.Thread(target=self._run, name="audit-writer", daemon=True)
        self._thread.start()

    def stop(self, timeout: float = 5.0) -> None:
        """Write what is pending and finish."""
        if self._thread is None:
            return
        self._stopping.set()
        try:
            self._queue.put_nowait(None)  # wakes the thread up
        except queue.Full:
            pass
        self._thread.join(timeout)
        self._thread = None

    def _run(self) -> None:
        while not self._stopping.is_set():
            self._purge_if_due()
            try:
                record = self._queue.get(timeout=60)
            except queue.Empty:
                continue
            self._process(record)
        self.drain()

    def drain(self) -> None:
        """Process everything in the queue in the current thread."""
        while True:
            try:
                record = self._queue.get_nowait()
            except queue.Empty:
                return
            self._process(record)

    def _process(self, record: AuditRecord | None) -> None:
        if record is None:
            return
        try:
            admitted, extra = self._admit(record)
            if admitted:
                self._write(record, extra)
        except Exception as exc:  # noqa: BLE001 - the writer thread has to survive any failure
            # Only the type: database messages carry the values of the row
            logger.error(
                "Auditoria não gravada no banco (%s): event=%s", type(exc).__name__, record.event_type
            )

    def _write(self, record: AuditRecord, extra: dict[str, Any]) -> None:
        with self.session_factory() as db:
            actor = db.get(User, record.actor_user_id) if record.actor_user_id else None
            label = record.actor_label or (mask_email(actor.email) if actor else None)
            db.add(
                AuditEvent(
                    created_at=record.created_at,
                    event_type=record.event_type,
                    status=EVENT_RULES.get(record.event_type, _DEFAULT_RULE).status,
                    actor_user_id=actor.id if actor else None,
                    actor_label=clean_text(label) if label else None,
                    ip_address=clean_text(record.ip_address)[:45],
                    resource_type=record.resource_type,
                    resource_id=record.resource_id,
                    resource_label=clean_text(record.resource_label) if record.resource_label else None,
                    details=clean_details({**extra, **record.details}),
                )
            )
            db.commit()

    # --- Flood protection ---------------------------------------------------------------

    def _count(self, key: str, ttl_seconds: int) -> int:
        if time.monotonic() >= self._redis_retry_at:
            try:
                return get_session_store().increment(key, ttl_seconds)
            except StoreUnavailableError:
                self._redis_retry_at = time.monotonic() + _REDIS_RETRY_SECONDS
        return self._fallback.increment(key, ttl_seconds)

    def _admit(self, record: AuditRecord) -> tuple[bool, dict[str, Any]]:
        """Whether to write the event, and the summary to add when it stands for discarded ones."""
        rule = EVENT_RULES.get(record.event_type, _DEFAULT_RULE)
        extra: dict[str, Any] = {}
        if rule.per_source_hour is not None:
            hits = self._count(f"audit:{record.event_type}:{record.source}", _HOUR)
            excess = hits - rule.per_source_hour
            if excess > 0:
                if excess not in _SUMMARY_AT:
                    return False, {}
                extra = {"suppressed": excess, "suppressed_scope": "source"}
        if rule.per_day is not None:
            excess = self._count(f"audit:{record.event_type}:total", _DAY) - rule.per_day
            if excess > 0:
                if excess not in _SUMMARY_AT:
                    return False, {}
                extra = {"suppressed": excess, "suppressed_scope": "all"}
        return True, extra

    # --- Retention ----------------------------------------------------------------------

    def _purge_if_due(self) -> None:
        if time.monotonic() < self._next_purge:
            return
        try:
            removed = purge_expired(self.session_factory)
            self._next_purge = time.monotonic() + PURGE_INTERVAL_SECONDS
            if removed:
                logger.info("Auditoria: %s eventos com mais de %s dias removidos.", removed, RETENTION_DAYS)
        except Exception as exc:  # noqa: BLE001 - the writer thread has to survive any failure
            self._next_purge = time.monotonic() + PURGE_RETRY_SECONDS
            logger.error("Limpeza da auditoria não executada (%s).", type(exc).__name__)


audit_store = AuditStore()
