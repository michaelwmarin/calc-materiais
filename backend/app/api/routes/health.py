"""Healthcheck endpoint compatible with standalone and CalcObra Hub."""

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.redis import get_session_store

router = APIRouter(tags=["health"])


@router.get("/health")
@router.get("/api/health")
def health_check(db: Session = Depends(get_db)) -> dict[str, str]:
    settings = get_settings()
    db_status = "ok"
    try:
        db.execute(text("SELECT 1"))
    except Exception:  # noqa: BLE001 - any failure means that the database is unavailable
        db_status = "degraded"

    redis_status = "ok" if get_session_store().ping() else "degraded"
    return {
        "status": "ok",
        "service": "calc-materiais-backend",
        "version": settings.app_version,
        "database": db_status,
        "redis": redis_status,
    }
