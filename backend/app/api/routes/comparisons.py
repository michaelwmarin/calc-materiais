"""Comparison of two scenarios of a room. It calculates and answers: nothing is saved."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.routes.projects import get_owned_project
from app.core.database import get_db
from app.models.user import User
from app.schemas.comparison import ComparisonRequest, ComparisonResponse
from app.services.comparison import compare_rooms

router = APIRouter(prefix="/api/projects/{project_id}/compare", tags=["comparisons"])


@router.post("", response_model=ComparisonResponse)
def compare_scenarios(
    project_id: str,
    payload: ComparisonRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ComparisonResponse:
    """POST only for the size of the scenarios. Not audited, as any other reading of the project."""
    get_owned_project(db, project_id, current_user)
    return compare_rooms(payload.a, payload.b, payload.loss_override_pct)
