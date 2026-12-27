"""Project (Obra) CRUD, shopping list, and CSV/PDF export routes."""

from datetime import UTC, datetime, timedelta
import re

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_current_user
from app.core.audit import audit
from app.core.database import get_db
from app.models.element import ProjectElement
from app.models.project import Project
from app.models.room import Room
from app.models.user import User
from app.schemas.calculation import ConstructionStage, ShoppingListResponse
from app.schemas.fields import PROJECT_NAME_MAX
from app.schemas.project import (
    ProjectCreate,
    ProjectDetailOut,
    ProjectSummaryOut,
    ProjectUpdate,
)
from app.services.aggregator import build_shopping_list
from app.services.branding import load_report_branding
from app.services.elements import copy_element_values, known_elements, serialize_element
from app.services.exporter import export_shopping_list_csv, export_shopping_list_pdf
from app.services.rooms import copy_room_values, serialize_room
from app.services.stages import STAGE_LABELS

router = APIRouter(prefix="/api/projects", tags=["projects"])

COPY_SUFFIX = " (Cópia)"


def get_owned_project(db: Session, project_id: str, user: User) -> Project:
    stmt = (
        select(Project)
        .options(selectinload(Project.rooms), selectinload(Project.elements))
        .where(Project.id == project_id)
    )
    project = db.scalar(stmt)
    if not project:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Obra não encontrada.")
    if project.owner_id != user.id and user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Sem permissão para esta obra.")
    return project


def lock_project(db: Session, project: Project) -> None:
    """Wait for whoever is changing the project, and read it again. SQLite has no row locks and ignores it.

    For what writes to several tables: saving a revision, restoring one and deleting the project. The project
    itself always goes first: in any other order, two of them could wait for each other forever.
    """
    fresh = {"populate_existing": True}
    if db.scalar(select(Project).where(Project.id == project.id).with_for_update(), execution_options=fresh) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Obra não encontrada.")
    for model in (Room, ProjectElement):
        db.scalars(select(model).where(model.project_id == project.id).with_for_update(), execution_options=fresh).all()
    db.expire(project, ["rooms", "elements"])


def _project_detail(project: Project) -> ProjectDetailOut:
    elements = [serialize_element(e) for e in known_elements(project)]
    return ProjectDetailOut(
        id=project.id,
        name=project.name,
        usage_type=project.usage_type,  # type: ignore[arg-type]
        notes=project.notes,
        technical_responsible=project.technical_responsible,
        art_rrt_number=project.art_rrt_number,
        permit_number=project.permit_number,
        address=project.address,
        room_count=len(project.rooms),
        element_count=len(elements),
        rooms=[serialize_room(r) for r in project.rooms],
        elements=elements,
        created_at=project.created_at,
        updated_at=project.updated_at,
    )


def _slugify_filename(name: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", name.strip().lower()).strip("-")
    return slug[:60] or "obra"


@router.get("", response_model=list[ProjectSummaryOut])
def list_projects(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ProjectSummaryOut]:
    stmt = (
        select(Project)
        .options(selectinload(Project.rooms), selectinload(Project.elements))
        .where(Project.owner_id == current_user.id)
        .order_by(Project.updated_at.desc())
    )
    projects = db.scalars(stmt).all()
    return [
        ProjectSummaryOut(
            id=p.id,
            name=p.name,
            usage_type=p.usage_type,  # type: ignore[arg-type]
            notes=p.notes,
            technical_responsible=p.technical_responsible,
            art_rrt_number=p.art_rrt_number,
            permit_number=p.permit_number,
            address=p.address,
            room_count=len(p.rooms),
            element_count=len(known_elements(p)),
            created_at=p.created_at,
            updated_at=p.updated_at,
        )
        for p in projects
    ]


@router.post("", response_model=ProjectDetailOut, status_code=status.HTTP_201_CREATED)
def create_project(
    payload: ProjectCreate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProjectDetailOut:
    project = Project(
        owner_id=current_user.id,
        name=payload.name.strip(),
        usage_type=payload.usage_type,
        notes=payload.notes.strip() if payload.notes else None,
        technical_responsible=(
            payload.technical_responsible.strip() if payload.technical_responsible else None
        ),
        art_rrt_number=payload.art_rrt_number.strip() if payload.art_rrt_number else None,
        permit_number=payload.permit_number.strip() if payload.permit_number else None,
        address=payload.address.strip() if payload.address else None,
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    audit("project_created", request, user=current_user.id, project=project.id, label=project.name)
    return _project_detail(project)


@router.get("/{project_id}", response_model=ProjectDetailOut)
def get_project(
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProjectDetailOut:
    project = get_owned_project(db, project_id, current_user)
    return _project_detail(project)


@router.put("/{project_id}", response_model=ProjectDetailOut)
def update_project(
    project_id: str,
    payload: ProjectUpdate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProjectDetailOut:
    project = get_owned_project(db, project_id, current_user)
    data = payload.model_dump(exclude_unset=True)
    for field, value in data.items():
        if isinstance(value, str):
            cleaned = value.strip()
            setattr(project, field, cleaned if cleaned else None)
        else:
            setattr(project, field, value)
    db.add(project)
    db.commit()
    db.refresh(project)
    audit(
        "project_updated",
        request,
        user=current_user.id,
        project=project.id,
        label=project.name,
        fields=",".join(sorted(data)),
    )
    project = get_owned_project(db, project_id, current_user)
    return _project_detail(project)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(
    project_id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    project = get_owned_project(db, project_id, current_user)
    name = project.name
    lock_project(db, project)
    db.delete(project)
    db.commit()
    audit("project_deleted", request, user=current_user.id, project=project_id, label=name)


@router.post(
    "/{project_id}/duplicate", response_model=ProjectDetailOut, status_code=status.HTTP_201_CREATED
)
def duplicate_project(
    project_id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProjectDetailOut:
    """Copy a project, its rooms and its other elements into the current user's own projects."""
    source = get_owned_project(db, project_id, current_user)
    copy = Project(
        owner_id=current_user.id,
        name=source.name[: PROJECT_NAME_MAX - len(COPY_SUFFIX)].rstrip() + COPY_SUFFIX,
        usage_type=source.usage_type,
        notes=source.notes,
        technical_responsible=source.technical_responsible,
        # The ART/RRT and the permit belong to the original project only
        art_rrt_number=None,
        permit_number=None,
        address=source.address,
    )
    now = datetime.now(UTC)
    for position, room in enumerate(source.rooms):
        copy.rooms.append(
            Room(
                **copy_room_values(room),
                # Rooms are listed by creation time: keep the original order
                created_at=now + timedelta(microseconds=position),
            )
        )
    for position, element in enumerate(source.elements):
        copy.elements.append(
            ProjectElement(**copy_element_values(element), created_at=now + timedelta(microseconds=position))
        )
    db.add(copy)
    db.commit()
    audit(
        "project_duplicated",
        request,
        user=current_user.id,
        project=copy.id,
        label=copy.name,
        source_project=source.id,
        rooms=len(copy.rooms),
        elements=len(copy.elements),
    )
    return get_project(copy.id, current_user, db)


@router.get("/{project_id}/shopping-list", response_model=ShoppingListResponse)
def get_shopping_list(
    project_id: str,
    loss_override_pct: float | None = Query(default=None, ge=0.0, le=50.0),
    stage: ConstructionStage | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ShoppingListResponse:
    project = get_owned_project(db, project_id, current_user)
    return build_shopping_list(project, project.rooms, loss_override_pct, stage)


def _audit_export(
    event: str, request: Request, user: User, project: Project, stage: ConstructionStage | None
) -> None:
    details = {"stage": stage} if stage else {}
    audit(event, request, user=user.id, project=project.id, label=project.name, **details)


def _export_filename(project: Project, stage: ConstructionStage | None, extension: str) -> str:
    suffix = f"-{_slugify_filename(STAGE_LABELS[stage])}" if stage else ""
    return f"calcmateriais-{_slugify_filename(project.name)}{suffix}.{extension}"


@router.get("/{project_id}/export/csv")
def download_shopping_list_csv(
    project_id: str,
    request: Request,
    loss_override_pct: float | None = Query(default=None, ge=0.0, le=50.0),
    stage: ConstructionStage | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    project = get_owned_project(db, project_id, current_user)
    shopping_list = build_shopping_list(project, project.rooms, loss_override_pct, stage)
    content = export_shopping_list_csv(project, shopping_list)
    _audit_export("export_csv", request, current_user, project, stage)
    filename = _export_filename(project, stage, "csv")
    return Response(
        content=content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/{project_id}/export/pdf")
def download_shopping_list_pdf(
    project_id: str,
    request: Request,
    loss_override_pct: float | None = Query(default=None, ge=0.0, le=50.0),
    stage: ConstructionStage | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    project = get_owned_project(db, project_id, current_user)
    shopping_list = build_shopping_list(project, project.rooms, loss_override_pct, stage)
    # The brand is the owner's, even when an administrator downloads the report
    branding = load_report_branding(db, project.owner_id)
    content = export_shopping_list_pdf(project, list(project.rooms), shopping_list, branding)
    _audit_export("export_pdf", request, current_user, project, stage)
    filename = _export_filename(project, stage, "pdf")
    return Response(
        content=content,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
