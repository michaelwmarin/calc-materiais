"""Revisions of a project (Obra): save the current state, list, compare, restore and delete."""

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, undefer
from sqlalchemy.orm.exc import StaleDataError

from app.api.deps import get_current_user
from app.api.routes.projects import get_owned_project, lock_project
from app.core.audit import audit
from app.core.database import get_db
from app.models.element import ProjectElement
from app.models.project import Project
from app.models.revision import ProjectRevision
from app.models.room import Room
from app.models.user import User
from app.schemas.comparison import MaterialList
from app.schemas.revision import (
    RevisionComparisonOut,
    RevisionCreate,
    RevisionDetailOut,
    RevisionInfo,
    RevisionListOut,
    RevisionOut,
    RevisionRestoreOut,
)
from app.services.comparison import compare_lists
from app.services.elements import known_elements
from app.services.revisions import (
    compare_inputs,
    dump_materials,
    read_inputs,
    replace_parts,
    snapshot_inputs,
    snapshot_materials,
    snapshot_parts,
)

router = APIRouter(prefix="/api/projects/{project_id}/revisions", tags=["revisions"])

MAX_REVISIONS_PER_PROJECT = 25
CURRENT = "current"
_NOT_RESTORED = [
    "Compras: orçado, preços e lançamentos",
    "Nome, tipo, endereço, observações e dados técnicos da obra",
    "Perda global da lista, que não é salva na obra",
]


def _conflict(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail)


def _get_revision(db: Session, project: Project, revision_id: str) -> ProjectRevision:
    revision = db.scalar(
        select(ProjectRevision)
        .options(undefer(ProjectRevision.inputs_snapshot), undefer(ProjectRevision.materials_snapshot))
        .where(ProjectRevision.id == revision_id, ProjectRevision.project_id == project.id)
    )
    if revision is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Revisão não encontrada.")
    return revision


def _add_revision(
    db: Session,
    project: Project,
    inputs: dict[str, Any],
    note: str | None,
    global_loss_pct: float | None,
    purpose: str = "salvar outra",
) -> ProjectRevision:
    # In a single query: whoever does not see a simultaneous save repeats its number, and is refused below
    saved, last = db.execute(
        select(func.count(), func.coalesce(func.max(ProjectRevision.revision_number), 0)).where(
            ProjectRevision.project_id == project.id
        )
    ).one()
    if saved >= MAX_REVISIONS_PER_PROJECT:
        raise _conflict(
            f"Esta obra já tem {MAX_REVISIONS_PER_PROJECT} revisões, que é o limite."
            f" Exclua uma revisão antiga para {purpose}."
        )
    revision = ProjectRevision(
        project_id=project.id,
        revision_number=last + 1,
        note=note,
        global_loss_pct=global_loss_pct,
        inputs_snapshot=inputs,
        materials_snapshot=dump_materials(snapshot_materials(project, global_loss_pct)),
    )
    db.add(revision)
    return revision


def _summary(revision: ProjectRevision, rooms: int, elements: int, items: int) -> RevisionOut:
    return RevisionOut(
        id=revision.id,
        revision_number=revision.revision_number,
        note=revision.note,
        global_loss_pct=revision.global_loss_pct,
        created_at=revision.created_at,
        room_count=rooms,
        element_count=elements,
        item_count=items,
    )


def _summary_of_loaded(revision: ProjectRevision) -> RevisionOut:
    inputs, items = revision.inputs_snapshot, revision.materials_snapshot["items"]
    return _summary(revision, len(inputs["rooms"]), len(inputs["elements"]), len(items))


def _audit_revision(event: str, request: Request, user: User, project: Project, revision: RevisionOut) -> None:
    audit(
        event,
        request,
        user=user.id,
        project=project.id,
        label=project.name,
        revision=revision.revision_number,
        rooms=revision.room_count,
        elements=revision.element_count,
        items=revision.item_count,
    )


@router.get("", response_model=RevisionListOut)
def list_revisions(
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RevisionListOut:
    """The database counts what is inside the snapshots, which are not read."""
    project = get_owned_project(db, project_id, current_user)
    rows = db.execute(
        select(
            ProjectRevision,
            func.json_array_length(ProjectRevision.inputs_snapshot["rooms"]),
            func.json_array_length(ProjectRevision.inputs_snapshot["elements"]),
            func.json_array_length(ProjectRevision.materials_snapshot["items"]),
        )
        .where(ProjectRevision.project_id == project.id)
        .order_by(ProjectRevision.revision_number.desc())
    )
    return RevisionListOut(limit=MAX_REVISIONS_PER_PROJECT, revisions=[_summary(*row) for row in rows])


@router.post("", response_model=RevisionOut, status_code=status.HTTP_201_CREATED)
def create_revision(
    project_id: str,
    payload: RevisionCreate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RevisionOut:
    project = get_owned_project(db, project_id, current_user)
    lock_project(db, project)
    inputs = snapshot_inputs(project)
    if not inputs["rooms"] and not inputs["elements"]:
        raise _conflict("Cadastre um cômodo ou um elemento antes de salvar uma revisão.")
    revision = _add_revision(db, project, inputs, payload.note, payload.global_loss_pct)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise _conflict("A obra mudou enquanto a revisão era salva. Atualize a página e tente de novo.") from None
    result = _summary_of_loaded(revision)
    _audit_revision("revision_created", request, current_user, project, result)
    return result


@router.get("/{revision_id}", response_model=RevisionDetailOut)
def get_revision(
    project_id: str,
    revision_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RevisionDetailOut:
    revision = _get_revision(db, get_owned_project(db, project_id, current_user), revision_id)
    rooms, elements = snapshot_parts(revision.inputs_snapshot)
    return RevisionDetailOut(
        **_summary_of_loaded(revision).model_dump(),
        project_name=revision.inputs_snapshot["project"]["name"],
        rooms=rooms,
        elements=elements,
        materials=MaterialList.model_validate(revision.materials_snapshot).items,
    )


@router.get("/{revision_id}/compare", response_model=RevisionComparisonOut)
def compare_revision(
    project_id: str,
    revision_id: str,
    against: str = Query(min_length=1, max_length=36, description="Outra revisão da obra, ou `current`"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RevisionComparisonOut:
    """A is the revision and B is `against`. The current state is calculated with the loss of the revision."""
    project = get_owned_project(db, project_id, current_user)
    first = _get_revision(db, project, revision_id)
    side_b: RevisionInfo
    if against == CURRENT:
        inputs, materials = snapshot_inputs(project), snapshot_materials(project, first.global_loss_pct)
        side_b = RevisionInfo(
            global_loss_pct=first.global_loss_pct,
            room_count=len(inputs["rooms"]),
            element_count=len(inputs["elements"]),
            item_count=len(materials.items),
        )
    else:
        second = _get_revision(db, project, against)
        inputs, materials = second.inputs_snapshot, MaterialList.model_validate(second.materials_snapshot)
        side_b = _summary_of_loaded(second)
    rooms, elements = compare_inputs(first.inputs_snapshot, inputs)
    return RevisionComparisonOut(
        a=_summary_of_loaded(first),
        b=side_b,
        rooms=rooms,
        elements=elements,
        materials=compare_lists(MaterialList.model_validate(first.materials_snapshot), materials),
    )


@router.post("/{revision_id}/restore", response_model=RevisionRestoreOut)
def restore_revision(
    project_id: str,
    revision_id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RevisionRestoreOut:
    """Put the rooms and elements of the revision in place of the current ones, which are saved before.

    All in one transaction. Purchases and the data of the project itself are left alone.
    """
    project = get_owned_project(db, project_id, current_user)
    lock_project(db, project)
    revision = _get_revision(db, project, revision_id)
    try:
        rooms, elements = read_inputs(revision.inputs_snapshot)
    except (KeyError, ValueError):
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Esta revisão tem dados que esta versão do sistema não aceita. A obra não foi alterada.",
        ) from None
    inputs = snapshot_inputs(project)
    safety = None
    try:
        if inputs["rooms"] or inputs["elements"]:
            note = f"Antes de restaurar Rev. {revision.revision_number}"
            safety = _add_revision(db, project, inputs, note, None, "restaurar: a obra atual é salva antes")
            db.flush()
        restored_rooms = replace_parts(db, Room, project.id, project.rooms, rooms)
        restored_elements = replace_parts(db, ProjectElement, project.id, known_elements(project), elements)
        db.commit()
    except (IntegrityError, StaleDataError):
        db.rollback()
        raise _conflict("A obra mudou enquanto era restaurada. Atualize a página e tente de novo.") from None
    except Exception:
        db.rollback()
        raise
    # Only this event: the revision saved along with it was not asked for, and is in the details
    audit(
        "revision_restored",
        request,
        user=current_user.id,
        project=project.id,
        label=project.name,
        revision=revision.revision_number,
        **({"safety_revision": safety.revision_number} if safety else {}),
        updated=restored_rooms.updated + restored_elements.updated,
        recreated=restored_rooms.recreated + restored_elements.recreated,
        removed=restored_rooms.removed + restored_elements.removed,
    )
    return RevisionRestoreOut(
        revision=_summary_of_loaded(revision),
        safety_revision=_summary_of_loaded(safety) if safety else None,
        rooms=restored_rooms,
        elements=restored_elements,
        unchanged=_NOT_RESTORED,
    )


@router.delete("/{revision_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_revision(
    project_id: str,
    revision_id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    project = get_owned_project(db, project_id, current_user)
    revision = _get_revision(db, project, revision_id)
    summary = _summary_of_loaded(revision)
    db.delete(revision)
    db.commit()
    _audit_revision("revision_deleted", request, current_user, project, summary)
