"""Project (Obra) CRUD, shopping list, and CSV/PDF export routes."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone
import re
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_current_user
from app.core.audit import audit
from app.core.database import get_db
from app.models.project import Project
from app.models.room import Room
from app.models.user import User
from app.schemas.calculation import (
    ConstructionStage,
    MasonryConfig,
    PaintingConfig,
    PlasterConfig,
    ShoppingListResponse,
    TilingConfig,
)
from app.schemas.fields import PROJECT_NAME_MAX
from app.schemas.project import (
    ProjectCreate,
    ProjectDetailOut,
    ProjectSummaryOut,
    ProjectUpdate,
)
from app.schemas.room import RoomOut
from app.services.aggregator import STAGE_LABELS, build_shopping_list
from app.services.calculator import calculate_room
from app.services.branding import load_report_branding
from app.services.exporter import export_shopping_list_csv, export_shopping_list_pdf

router = APIRouter(prefix="/api/projects", tags=["projects"])

COPY_SUFFIX = " (Cópia)"


def serialize_room(room: Room) -> RoomOut:
    calc = calculate_room(
        width_m=room.width_m,
        length_m=room.length_m,
        ceiling_height_m=room.ceiling_height_m,
        openings_area_m2=room.openings_area_m2,
        surface_type=room.surface_type,  # type: ignore[arg-type]
        masonry_config=room.masonry_config,
        plaster_config=room.plaster_config,
        tiling_config=room.tiling_config,
        painting_config=room.painting_config,
    )
    return RoomOut(
        id=room.id,
        project_id=room.project_id,
        name=room.name,
        surface_type=room.surface_type,  # type: ignore[arg-type]
        width_m=room.width_m,
        length_m=room.length_m,
        ceiling_height_m=room.ceiling_height_m,
        openings_area_m2=room.openings_area_m2,
        masonry_config=MasonryConfig.model_validate(room.masonry_config) if room.masonry_config else None,
        plaster_config=PlasterConfig.model_validate(room.plaster_config) if room.plaster_config else None,
        tiling_config=TilingConfig.model_validate(room.tiling_config) if room.tiling_config else None,
        painting_config=PaintingConfig.model_validate(room.painting_config) if room.painting_config else None,
        calculation=calc,
        created_at=room.created_at,
        updated_at=room.updated_at,
    )


def get_owned_project(db: Session, project_id: str, user: User) -> Project:
    stmt = (
        select(Project)
        .options(selectinload(Project.rooms))
        .where(Project.id == project_id)
    )
    project = db.scalar(stmt)
    if not project:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Obra não encontrada.")
    if project.owner_id != user.id and user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Sem permissão para esta obra.")
    return project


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
        .options(selectinload(Project.rooms))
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
    return ProjectDetailOut(
        id=project.id,
        name=project.name,
        usage_type=project.usage_type,  # type: ignore[arg-type]
        notes=project.notes,
        technical_responsible=project.technical_responsible,
        art_rrt_number=project.art_rrt_number,
        permit_number=project.permit_number,
        address=project.address,
        room_count=0,
        rooms=[],
        created_at=project.created_at,
        updated_at=project.updated_at,
    )


@router.get("/{project_id}", response_model=ProjectDetailOut)
def get_project(
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProjectDetailOut:
    project = get_owned_project(db, project_id, current_user)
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
        rooms=[serialize_room(r) for r in project.rooms],
        created_at=project.created_at,
        updated_at=project.updated_at,
    )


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
        rooms=[serialize_room(r) for r in project.rooms],
        created_at=project.created_at,
        updated_at=project.updated_at,
    )


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(
    project_id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    project = get_owned_project(db, project_id, current_user)
    name = project.name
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
    """Copy a project and its rooms into the current user's own projects."""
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
    now = datetime.now(timezone.utc)
    for position, room in enumerate(source.rooms):
        copy.rooms.append(
            Room(
                name=room.name,
                surface_type=room.surface_type,
                width_m=room.width_m,
                length_m=room.length_m,
                ceiling_height_m=room.ceiling_height_m,
                openings_area_m2=room.openings_area_m2,
                masonry_config=deepcopy(room.masonry_config),
                plaster_config=deepcopy(room.plaster_config),
                tiling_config=deepcopy(room.tiling_config),
                painting_config=deepcopy(room.painting_config),
                # Rooms are listed by creation time: keep the original order
                created_at=now + timedelta(microseconds=position),
            )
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
