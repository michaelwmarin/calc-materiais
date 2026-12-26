"""Room / Surface CRUD routes scoped to a Project (Obra)."""

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.routes.projects import get_owned_project
from app.core.audit import audit
from app.core.database import get_db
from app.models.room import Room
from app.models.user import User
from app.schemas.calculation import ExtrasConfig
from app.schemas.room import RoomCreate, RoomOut, RoomUpdate, check_opening_positions
from app.services.rooms import room_from_payload, serialize_room

router = APIRouter(prefix="/api/projects/{project_id}/rooms", tags=["rooms"])


def _audit_room(
    event: str, request: Request, user: User, project_id: str, room_id: str, name: str
) -> None:
    audit(event, request, user=user.id, project=project_id, room=room_id, label=name)


@router.get("", response_model=list[RoomOut])
def list_rooms(
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[RoomOut]:
    project = get_owned_project(db, project_id, current_user)
    return [serialize_room(r) for r in project.rooms]


@router.post("", response_model=RoomOut, status_code=status.HTTP_201_CREATED)
def create_room(
    project_id: str,
    payload: RoomCreate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RoomOut:
    project = get_owned_project(db, project_id, current_user)
    room = Room(project_id=project.id, **room_from_payload(payload))
    db.add(room)
    db.commit()
    db.refresh(room)
    _audit_room("room_created", request, current_user, project.id, room.id, room.name)
    return serialize_room(room)


@router.put("/{room_id}", response_model=RoomOut)
def update_room(
    project_id: str,
    room_id: str,
    payload: RoomUpdate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RoomOut:
    project = get_owned_project(db, project_id, current_user)
    room = db.get(Room, room_id)
    if not room or room.project_id != project.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cômodo não encontrado.")

    data = payload.model_dump(exclude_unset=True)
    for field, value in data.items():
        if field == "name" and isinstance(value, str):
            setattr(room, field, value.strip())
        else:
            setattr(room, field, value)

    # Any of the measures may come alone: what counts is the room as it will be saved
    if data.keys() & {"surface_type", "width_m", "length_m", "extras_config"}:
        extras = ExtrasConfig.model_validate(room.extras_config) if room.extras_config else None
        try:
            check_opening_positions(room.surface_type, room.width_m, room.length_m, extras)  # type: ignore[arg-type]
        except ValueError as exc:
            db.rollback()
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc

    db.add(room)
    db.commit()
    db.refresh(room)
    _audit_room("room_updated", request, current_user, project.id, room.id, room.name)
    return serialize_room(room)


@router.delete("/{room_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_room(
    project_id: str,
    room_id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    project = get_owned_project(db, project_id, current_user)
    room = db.get(Room, room_id)
    if not room or room.project_id != project.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cômodo não encontrado.")
    name = room.name
    db.delete(room)
    db.commit()
    _audit_room("room_deleted", request, current_user, project_id, room_id, name)
