"""Public legal texts: read without a session by /termos and /privacidade."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.legal import PublicLegal
from app.services.legal import public_legal

router = APIRouter(prefix="/api/legal", tags=["legal"])


@router.get("", response_model=PublicLegal)
def get_legal(db: Session = Depends(get_db)) -> PublicLegal:
    return public_legal(db)
