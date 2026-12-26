"""CRUD routes of the elements outside the rooms, scoped to a Project (Obra)."""

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.routes.projects import get_owned_project
from app.core.audit import audit
from app.core.database import get_db
from app.models.element import ProjectElement
from app.models.project import Project
from app.models.user import User
from app.schemas.element import ElementCreate, ElementOut, ElementUpdate
from app.services.elements import known_elements, serialize_element, validate_config

router = APIRouter(prefix="/api/projects/{project_id}/elements", tags=["elements"])


def _audit_element(event: str, request: Request, user: User, element: ProjectElement) -> None:
    audit(event, request, user=user.id, project=element.project_id, element=element.id, label=element.name)


def _get_element(project: Project, element_id: str) -> ProjectElement:
    for element in known_elements(project):
        if element.id == element_id:
            return element
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Elemento não encontrado.")


@router.get("", response_model=list[ElementOut])
def list_elements(
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ElementOut]:
    return [serialize_element(e) for e in known_elements(get_owned_project(db, project_id, current_user))]


@router.post("", response_model=ElementOut, status_code=status.HTTP_201_CREATED)
def create_element(
    project_id: str,
    payload: ElementCreate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ElementOut:
    project = get_owned_project(db, project_id, current_user)
    element = ProjectElement(project_id=project.id, **payload.model_dump())
    db.add(element)
    db.commit()
    db.refresh(element)
    _audit_element("element_created", request, current_user, element)
    return serialize_element(element)


@router.put("/{element_id}", response_model=ElementOut)
def update_element(
    project_id: str,
    element_id: str,
    payload: ElementUpdate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ElementOut:
    element = _get_element(get_owned_project(db, project_id, current_user), element_id)
    if payload.element_type is not None and payload.element_type != element.element_type:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="O tipo do elemento não pode mudar.")
    if payload.config is not None:
        try:
            element.config = validate_config(element.element_type, payload.config).model_dump()
        except ValidationError as exc:
            # The same answer as for a body that FastAPI refuses by itself
            errors = [{**error, "loc": ("body", "config", *error["loc"])} for error in exc.errors(include_url=False)]
            raise RequestValidationError(errors) from exc
    if payload.name is not None:
        element.name = payload.name
    db.commit()
    db.refresh(element)
    _audit_element("element_updated", request, current_user, element)
    return serialize_element(element)


@router.delete("/{element_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_element(
    project_id: str,
    element_id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    element = _get_element(get_owned_project(db, project_id, current_user), element_id)
    db.delete(element)
    db.commit()
    # Deleted and committed: the object keeps what it had loaded
    _audit_element("element_deleted", request, current_user, element)
