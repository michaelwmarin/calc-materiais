"""Audit log schemas (admin only)."""

from typing import Any, Literal

from pydantic import BaseModel

from app.schemas.fields import UtcDatetime

AuditStatus = Literal["success", "failure", "blocked"]


class AuditEventOut(BaseModel):
    id: int
    created_at: UtcDatetime
    event_type: str
    status: AuditStatus
    actor_user_id: str | None = None
    actor_name: str | None = None  # current data of the user, while the account exists
    actor_email: str | None = None
    actor_label: str | None = None
    ip_address: str
    resource_type: str | None = None
    resource_id: str | None = None
    resource_label: str | None = None
    details: dict[str, Any] | None = None


class AuditLogPage(BaseModel):
    items: list[AuditEventOut]
    total: int
    page: int
    page_size: int
    retention_days: int
