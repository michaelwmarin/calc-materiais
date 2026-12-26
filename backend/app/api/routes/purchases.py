"""Purchases of a project (Obra): frozen budget and purchase entries. Every change returns the new summary."""

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.routes.projects import get_owned_project
from app.core.audit import audit
from app.core.database import get_db
from app.models.project import Project
from app.models.purchase import PurchaseEntry, PurchaseItem, PurchasePlan
from app.models.user import User
from app.schemas.purchase import (
    PurchaseEntryCreate,
    PurchaseEntryIn,
    PurchaseItemUpdate,
    PurchaseSummaryOut,
    to_cents,
)
from app.services.purchases import build_summary, copy_to_budget, current_items, remaining_quantity

router = APIRouter(prefix="/api/projects/{project_id}/purchases", tags=["purchases"])

MAX_ENTRIES_PER_ITEM = 200


def _conflict(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail)


def _lock_plan(db: Session, project_id: str) -> PurchasePlan:
    """The row lock puts simultaneous changes to the same project in line."""
    plan = db.scalar(select(PurchasePlan).where(PurchasePlan.project_id == project_id).with_for_update())
    if plan is None:
        raise _conflict("As compras desta obra ainda não foram iniciadas.")
    return plan


def _items(db: Session, project_id: str) -> list[PurchaseItem]:
    return list(db.scalars(select(PurchaseItem).where(PurchaseItem.project_id == project_id)))


def _entries(db: Session, project_id: str, item_key: str | None = None) -> list[PurchaseEntry]:
    query = select(PurchaseEntry).where(PurchaseEntry.project_id == project_id)
    if item_key is not None:
        query = query.where(PurchaseEntry.item_key == item_key)
    return list(db.scalars(query.order_by(PurchaseEntry.purchased_on, PurchaseEntry.created_at)))


def _get_item(db: Session, project_id: str, item_key: str) -> PurchaseItem:
    item = db.scalar(
        select(PurchaseItem).where(PurchaseItem.project_id == project_id, PurchaseItem.item_key == item_key)
    )
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Material não encontrado no orçado.")
    return item


def _get_entry(db: Session, project_id: str, entry_id: str) -> PurchaseEntry:
    entry = db.get(PurchaseEntry, entry_id)
    if entry is None or entry.project_id != project_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Compra não encontrada.")
    return entry


def _summary(db: Session, project: Project) -> PurchaseSummaryOut:
    plan = db.get(PurchasePlan, project.id)
    if plan is None:
        return build_summary(project, None, [], [])
    return build_summary(project, plan, _items(db, project.id), _entries(db, project.id))


def _fill_entry(entry: PurchaseEntry, payload: PurchaseEntryIn) -> None:
    """Everything but the quantity, which must already be set: the total depends on it."""
    entry.unit_price = payload.unit_price
    entry.total_paid = payload.total_paid
    if payload.unit_price is not None:
        entry.total_paid = to_cents(entry.quantity * payload.unit_price)
    # Without a date, today in Brasília (UTC-3 all year round)
    entry.purchased_on = payload.purchased_on or (datetime.now(timezone.utc) - timedelta(hours=3)).date()
    entry.supplier = payload.supplier or None
    entry.note = payload.note or None


def _audit_entry(event: str, request: Request, user: User, project: Project, entry: PurchaseEntry) -> None:
    # `item`, and not `item_key`: the audit discards any detail whose name has "key" in it
    audit(
        event,
        request,
        user=user.id,
        project=project.id,
        label=project.name,
        item=entry.item_key,
        purchase=entry.id,
    )


@router.get("", response_model=PurchaseSummaryOut)
def get_purchases(
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PurchaseSummaryOut:
    return _summary(db, get_owned_project(db, project_id, current_user))


@router.post("/start", response_model=PurchaseSummaryOut, status_code=status.HTTP_201_CREATED)
def start_purchases(
    project_id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PurchaseSummaryOut:
    """Freeze the current shopping list as the budget."""
    project = get_owned_project(db, project_id, current_user)
    current = current_items(project)
    if not current:
        raise _conflict("Não há materiais calculados nesta obra para iniciar as compras.")
    try:
        db.add(PurchasePlan(project_id=project.id))
        db.flush()
        for position, material in enumerate(current):
            item = PurchaseItem(project_id=project.id, item_key=material.item_key)
            copy_to_budget(material, position, item)
            db.add(item)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise _conflict("As compras desta obra já foram iniciadas.") from None
    audit(
        "purchase_plan_started",
        request,
        user=current_user.id,
        project=project.id,
        label=project.name,
        items=len(current),
    )
    return _summary(db, project)


@router.post("/refresh", response_model=PurchaseSummaryOut)
def refresh_budget(
    project_id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PurchaseSummaryOut:
    """Replace the budget with the current calculation. Purchases and planned prices are kept."""
    project = get_owned_project(db, project_id, current_user)
    plan = _lock_plan(db, project.id)
    frozen = {item.item_key: item for item in _items(db, project.id)}
    bought = {entry.item_key for entry in _entries(db, project.id)}
    current = current_items(project)
    for position, material in enumerate(current):
        item = frozen.pop(str(material.item_key), None)
        if item is None:
            item = PurchaseItem(project_id=project.id, item_key=material.item_key)
            db.add(item)
        copy_to_budget(material, position, item)
    for key, item in frozen.items():
        if key in bought:
            item.budgeted_quantity = 0  # type: ignore[assignment]
            item.packaging_note = None
        else:
            db.delete(item)
    plan.budgeted_at = datetime.now(timezone.utc)
    db.commit()
    audit(
        "purchase_plan_updated",
        request,
        user=current_user.id,
        project=project.id,
        label=project.name,
        items=len(current),
    )
    return _summary(db, project)


@router.patch("/items/{item_key}", response_model=PurchaseSummaryOut)
def update_item(
    project_id: str,
    item_key: str,
    payload: PurchaseItemUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PurchaseSummaryOut:
    """Set or clear the planned price, or the manual check."""
    project = get_owned_project(db, project_id, current_user)
    _lock_plan(db, project.id)
    item = _get_item(db, project.id, item_key)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(item, field, value)
    db.commit()
    return _summary(db, project)


@router.post("/entries", response_model=PurchaseSummaryOut, status_code=status.HTTP_201_CREATED)
def create_entry(
    project_id: str,
    payload: PurchaseEntryCreate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PurchaseSummaryOut:
    project = get_owned_project(db, project_id, current_user)
    _lock_plan(db, project.id)
    item = _get_item(db, project.id, payload.item_key)
    previous = _entries(db, project.id, item.item_key)
    if len(previous) >= MAX_ENTRIES_PER_ITEM:
        raise _conflict(f"Este material já tem {MAX_ENTRIES_PER_ITEM} compras lançadas.")
    quantity = remaining_quantity(item, previous) if payload.buy_remaining else payload.quantity
    if not quantity:
        raise _conflict("Não falta comprar nada deste material.")
    entry = PurchaseEntry(project_id=project.id, item_key=item.item_key, quantity=quantity)
    _fill_entry(entry, payload)
    db.add(entry)
    db.commit()
    _audit_entry("purchase_created", request, current_user, project, entry)
    return _summary(db, project)


@router.put("/entries/{entry_id}", response_model=PurchaseSummaryOut)
def update_entry(
    project_id: str,
    entry_id: str,
    payload: PurchaseEntryIn,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PurchaseSummaryOut:
    project = get_owned_project(db, project_id, current_user)
    _lock_plan(db, project.id)
    entry = _get_entry(db, project.id, entry_id)
    entry.quantity = payload.quantity
    _fill_entry(entry, payload)
    db.commit()
    _audit_entry("purchase_updated", request, current_user, project, entry)
    return _summary(db, project)


@router.delete("/entries/{entry_id}", response_model=PurchaseSummaryOut)
def delete_entry(
    project_id: str,
    entry_id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PurchaseSummaryOut:
    project = get_owned_project(db, project_id, current_user)
    _lock_plan(db, project.id)
    entry = _get_entry(db, project.id, entry_id)
    db.delete(entry)
    db.flush()
    item = _get_item(db, project.id, entry.item_key)
    if not item.budgeted_quantity and not _entries(db, project.id, item.item_key):
        db.delete(item)  # out of the calculation, it was only kept for its purchases
    db.commit()
    _audit_entry("purchase_deleted", request, current_user, project, entry)
    return _summary(db, project)
