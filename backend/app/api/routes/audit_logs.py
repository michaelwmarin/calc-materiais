"""Audit log reading, for administrators."""

from datetime import datetime, timedelta, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.core.audit_store import RETENTION_DAYS
from app.core.database import get_db
from app.models.audit_event import AuditEvent
from app.models.user import User
from app.schemas.audit import AuditEventOut, AuditLogPage, AuditStatus

router = APIRouter(prefix="/api/admin", tags=["admin"])


@router.get("/audit-logs", response_model=AuditLogPage)
def list_audit_logs(
    _: Annotated[User, Depends(require_admin)],
    db: Annotated[Session, Depends(get_db)],
    page: Annotated[int, Query(ge=1, le=10_000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
    days: Annotated[int, Query(ge=1, le=RETENTION_DAYS)] = 7,
    event_type: Annotated[str | None, Query(max_length=48)] = None,
    status: AuditStatus | None = None,
    q: Annotated[str | None, Query(max_length=80)] = None,
) -> AuditLogPage:
    """Newest first. `q` looks into the user, the IP address and the resource."""
    filters = [AuditEvent.created_at >= datetime.now(timezone.utc) - timedelta(days=days)]
    if event_type:
        filters.append(AuditEvent.event_type == event_type)
    if status:
        filters.append(AuditEvent.status == status)
    if q and (text := q.strip()):
        columns = (
            User.email, User.full_name, AuditEvent.actor_label, AuditEvent.ip_address,
            AuditEvent.resource_label, AuditEvent.resource_id,
        )
        filters.append(or_(*(column.icontains(text, autoescape=True) for column in columns)))

    joined = select(AuditEvent, User.full_name, User.email).outerjoin(
        User, User.id == AuditEvent.actor_user_id
    )
    total = db.scalar(select(func.count()).select_from(joined.where(*filters).subquery())) or 0
    rows = db.execute(
        joined.where(*filters)
        .order_by(AuditEvent.created_at.desc(), AuditEvent.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return AuditLogPage(
        items=[
            AuditEventOut(
                id=event.id,
                created_at=event.created_at,
                event_type=event.event_type,
                status=event.status,
                actor_user_id=event.actor_user_id,
                actor_name=name,
                actor_email=email,
                actor_label=event.actor_label,
                ip_address=event.ip_address,
                resource_type=event.resource_type,
                resource_id=event.resource_id,
                resource_label=event.resource_label,
                details=event.details,
            )
            for event, name, email in rows
        ],
        total=total,
        page=page,
        page_size=page_size,
        retention_days=RETENTION_DAYS,
    )
