"""Ready-to-clone project template routes."""

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.routes.projects import serialize_room
from app.core.audit import audit
from app.core.database import get_db
from app.models.project import Project
from app.models.room import Room
from app.models.user import User
from app.schemas.project import ProjectDetailOut, ProjectTemplateOut, RoomTemplateOut
from app.services.templates import get_template, list_room_templates, list_templates

router = APIRouter(prefix="/api/templates", tags=["templates"])


@router.get("", response_model=list[ProjectTemplateOut])
def get_project_templates(
    _: User = Depends(get_current_user),
) -> list[ProjectTemplateOut]:
    return [ProjectTemplateOut.model_validate(tpl) for tpl in list_templates()]


@router.get("/rooms", response_model=list[RoomTemplateOut])
def get_room_templates(
    _: User = Depends(get_current_user),
) -> list[RoomTemplateOut]:
    return [RoomTemplateOut.model_validate(tpl) for tpl in list_room_templates()]


@router.post("/{slug}/clone", response_model=ProjectDetailOut, status_code=status.HTTP_201_CREATED)
def clone_project_template(
    slug: str,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProjectDetailOut:
    tpl = get_template(slug)
    if not tpl:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Obra-modelo não encontrada.",
        )

    project = Project(
        owner_id=current_user.id,
        name=tpl["name"],
        usage_type=tpl["usage_type"],
        notes=tpl.get("notes"),
    )
    db.add(project)
    db.flush()

    created_rooms: list[Room] = []
    for r in tpl["rooms"]:
        room = Room(
            project_id=project.id,
            name=r["name"],
            surface_type=r.get("surface_type", "AMBIENTE"),
            width_m=r.get("width_m", 0.0),
            length_m=r.get("length_m", 1.0),
            ceiling_height_m=r.get("ceiling_height_m", 2.7),
            openings_area_m2=r.get("openings_area_m2", 0.0),
            masonry_config=r.get("masonry_config"),
            plaster_config=r.get("plaster_config"),
            tiling_config=r.get("tiling_config"),
            painting_config=r.get("painting_config"),
        )
        db.add(room)
        created_rooms.append(room)

    db.commit()
    db.refresh(project)
    for room in created_rooms:
        db.refresh(room)
    audit(
        "project_created",
        request,
        user=current_user.id,
        project=project.id,
        label=project.name,
        template=slug,
    )

    return ProjectDetailOut(
        id=project.id,
        name=project.name,
        usage_type=project.usage_type,  # type: ignore[arg-type]
        notes=project.notes,
        technical_responsible=project.technical_responsible,
        art_rrt_number=project.art_rrt_number,
        permit_number=project.permit_number,
        address=project.address,
        room_count=len(created_rooms),
        rooms=[serialize_room(room) for room in created_rooms],
        created_at=project.created_at,
        updated_at=project.updated_at,
    )
