"""Revisions of a project (Obra): save the current state, list, compare and delete."""

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, undefer

from app.api.deps import get_current_user
from app.api.routes.projects import get_owned_project
from app.core.audit import audit
from app.core.database import get_db
from app.models.project import Project
from app.models.revision import ProjectRevision
from app.models.user import User
from app.schemas.comparison import MaterialList
from app.schemas.revision import (
    RevisionComparisonOut,
    RevisionCreate,
    RevisionDetailOut,
    RevisionInfo,
    RevisionListOut,
    RevisionOut,
)
from app.services.comparison import compare_lists
from app.services.revisions import (
    compare_inputs,
    dump_materials,
    snapshot_inputs,
    snapshot_materials,
    snapshot_parts,
)

router = APIRouter(prefix="/api/projects/{project_id}/revisions", tags=["revisions"])

MAX_REVISIONS_PER_PROJECT = 25
CURRENT = "current"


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
    inputs = snapshot_inputs(project)
    if not inputs["rooms"] and not inputs["elements"]:
        raise _conflict("Cadastre um cômodo ou um elemento antes de salvar uma revisão.")
    # In a single query: whoever does not see a simultaneous save repeats its number, and is refused below
    saved, last = db.execute(
        select(func.count(), func.coalesce(func.max(ProjectRevision.revision_number), 0)).where(
            ProjectRevision.project_id == project.id
        )
    ).one()
    if saved >= MAX_REVISIONS_PER_PROJECT:
        raise _conflict(
            f"Esta obra já tem {MAX_REVISIONS_PER_PROJECT} revisões, que é o limite."
            " Exclua uma revisão antiga para salvar outra."
        )
    materials = snapshot_materials(project, payload.global_loss_pct)
    revision = ProjectRevision(
        project_id=project.id,
        revision_number=last + 1,
        note=payload.note,
        global_loss_pct=payload.global_loss_pct,
        inputs_snapshot=inputs,
        materials_snapshot=dump_materials(materials),
    )
    db.add(revision)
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
