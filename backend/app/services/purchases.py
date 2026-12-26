"""Budgeted × purchased: freezes the shopping list and compares it with what was bought."""

from collections import defaultdict
from collections.abc import Iterable
from decimal import Decimal

from app.models.project import Project
from app.models.purchase import PurchaseEntry, PurchaseItem, PurchasePlan
from app.schemas.calculation import ShoppingListItem
from app.schemas.purchase import (
    BudgetChange,
    PurchaseEntryOut,
    PurchaseItemOut,
    PurchaseStageOut,
    PurchaseStatus,
    PurchaseSummaryOut,
    PurchaseTotals,
    to_cents,
)
from app.services.aggregator import build_shopping_list
from app.services.stages import STAGE_LABELS

ZERO = Decimal(0)
_THOUSANDTH = Decimal("0.001")
_STAGE_ORDER = {stage: position for position, stage in enumerate(STAGE_LABELS)}


def _budgeted(item: ShoppingListItem) -> Decimal:
    """What has to be bought: for liquids, the closed cans and gallons and not the calculated volume."""
    quantity = item.quantity if item.package_quantity is None else item.package_quantity
    # str(): the shortest text of the float is the quantity shown on screen
    return Decimal(str(quantity)).quantize(_THOUSANDTH)


def current_items(project: Project) -> list[ShoppingListItem]:
    return build_shopping_list(project, project.rooms).items


def copy_to_budget(item: ShoppingListItem, position: int, target: PurchaseItem) -> None:
    """Fill the budgeted fields; the planned price and the manual check stay as they are."""
    target.position = position
    target.stage = str(item.stage)
    target.material = item.material
    target.specification = item.specification
    target.unit = item.unit
    target.packaging_note = item.packaging_note
    target.budgeted_quantity = _budgeted(item)


def remaining_quantity(item: PurchaseItem, entries: Iterable[PurchaseEntry]) -> Decimal:
    return max(ZERO, item.budgeted_quantity - sum((e.quantity for e in entries), ZERO))


def _status(budgeted: Decimal, purchased: Decimal, checked: bool) -> PurchaseStatus:
    if purchased > budgeted:
        return "EXCESSO"
    if purchased == budgeted:
        return "COMPRADO"
    if checked:
        return "CONFERIDO"
    return "PARCIAL" if purchased else "PENDENTE"


def _describe_item(item: PurchaseItem, entries: list[PurchaseEntry]) -> PurchaseItemOut:
    budgeted = item.budgeted_quantity
    purchased = sum((e.quantity for e in entries), ZERO)
    spent = sum((e.total_paid for e in entries if e.total_paid is not None), ZERO)
    unpriced = sum(e.total_paid is None for e in entries)
    done = item.checked or purchased >= budgeted

    price = item.planned_unit_price
    deviation = None
    # Until the item is closed, only what was already bought is compared: a partial purchase is not a saving
    if price is not None and not unpriced and (entries or done):
        deviation = spent - to_cents(price * (budgeted if done else purchased))

    return PurchaseItemOut(
        item_key=item.item_key,
        stage=item.stage,  # type: ignore[arg-type]
        material=item.material,
        specification=item.specification,
        unit=item.unit,
        packaging_note=item.packaging_note,
        in_budget=budgeted > 0,
        budgeted=budgeted,
        purchased=purchased,
        remaining=max(ZERO, budgeted - purchased),
        excess=max(ZERO, purchased - budgeted),
        quantity_deviation=purchased - budgeted,
        status=_status(budgeted, purchased, item.checked),
        checked=item.checked,
        done=done,
        planned_unit_price=price,
        planned_total=None if price is None else to_cents(price * budgeted),
        spent=spent,
        unpriced_count=unpriced,
        value_deviation=deviation,
        entries=[PurchaseEntryOut.model_validate(e, from_attributes=True) for e in entries],
    )


def _sum_known(values: Iterable[Decimal | None]) -> Decimal | None:
    known = [v for v in values if v is not None]
    return sum(known, ZERO) if known else None


def _totals(items: list[PurchaseItemOut]) -> dict[str, object]:
    return {
        "item_count": len(items),
        "done_count": sum(i.done for i in items),
        "over_count": sum(i.status == "EXCESSO" for i in items),
        "unpriced_count": sum(i.unpriced_count for i in items),
        "spent": sum((i.spent for i in items), ZERO),
        "planned_total": _sum_known(i.planned_total for i in items),
        "value_deviation": _sum_known(i.value_deviation for i in items),
    }


def _find_changes(items: list[PurchaseItem], current: list[ShoppingListItem]) -> list[BudgetChange]:
    now = {str(i.item_key): i for i in current}
    changes = [
        BudgetChange(
            item_key=item.item_key,
            material=item.material,
            unit=item.unit,
            budgeted=item.budgeted_quantity,
            current=_budgeted(now[item.item_key]) if item.item_key in now else None,
        )
        for item in items
        # An item already kept only for its purchases is not a change
        if (item.item_key in now or item.budgeted_quantity)
        and (item.item_key not in now or _budgeted(now[item.item_key]) != item.budgeted_quantity)
    ]
    frozen = {item.item_key for item in items}
    changes += [
        BudgetChange(item_key=key, material=i.material, unit=i.unit, budgeted=None, current=_budgeted(i))
        for key, i in now.items()
        if key not in frozen
    ]
    return changes


def build_summary(
    project: Project,
    plan: PurchasePlan | None,
    items: Iterable[PurchaseItem],
    entries: Iterable[PurchaseEntry],
) -> PurchaseSummaryOut:
    """`entries` come from the oldest to the newest."""
    if plan is None:
        return PurchaseSummaryOut(project_id=project.id)
    by_key: dict[str, list[PurchaseEntry]] = defaultdict(list)
    for entry in entries:
        by_key[entry.item_key].append(entry)
    frozen = sorted(items, key=lambda i: (_STAGE_ORDER.get(i.stage, 99), not i.budgeted_quantity, i.position))
    described = [_describe_item(item, by_key[item.item_key]) for item in frozen]
    changes = _find_changes(frozen, current_items(project))
    stages = [s for s in STAGE_LABELS if any(i.stage == s for i in described)]
    return PurchaseSummaryOut(
        project_id=project.id,
        started_at=plan.started_at,
        budgeted_at=plan.budgeted_at,
        diverged=bool(changes),
        changes=changes,
        totals=PurchaseTotals(**_totals(described)),  # type: ignore[arg-type]
        stages=[
            PurchaseStageOut(stage=s, **_totals([i for i in described if i.stage == s]))  # type: ignore[arg-type]
            for s in stages
        ],
        items=described,
    )
