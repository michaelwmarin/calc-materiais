"""Purchases (Orçado × Comprado). Decimals travel as text in the responses, so nothing is lost in a float."""

from datetime import date, datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal
from typing import Annotated, Literal, Self

from pydantic import BaseModel, Field, PlainSerializer, StringConstraints, field_validator, model_validator

from app.models.purchase import ITEM_KEY_MAX, NOTE_MAX, SUPPLIER_MAX
from app.schemas.calculation import ConstructionStage

CENT = Decimal("0.01")
MAX_TOTAL = Decimal(100_000_000)

PurchaseStatus = Literal["PENDENTE", "PARCIAL", "COMPRADO", "EXCESSO", "CONFERIDO"]


def to_cents(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def _trimmed(value: Decimal) -> str:
    text = f"{value:f}"
    return text.rstrip("0").rstrip(".") if "." in text else text


def _price(value: Decimal) -> str:
    """At least the cents, and the other decimals only when they exist."""
    return f"{to_cents(value):f}" if value == to_cents(value) else _trimmed(value)


Quantity = Annotated[Decimal, PlainSerializer(_trimmed, return_type=str)]
Money = Annotated[Decimal, PlainSerializer(lambda v: f"{to_cents(v):f}", return_type=str)]
UnitPrice = Annotated[Decimal, PlainSerializer(_price, return_type=str)]

QuantityIn = Annotated[Decimal, Field(gt=0, le=10_000_000, decimal_places=3)]
UnitPriceIn = Annotated[Decimal, Field(ge=0, le=100_000, decimal_places=4)]
TotalIn = Annotated[Decimal, Field(ge=0, le=MAX_TOTAL, decimal_places=2)]


Supplier = Annotated[str, StringConstraints(strip_whitespace=True, max_length=SUPPLIER_MAX)]
Note = Annotated[str, StringConstraints(strip_whitespace=True, max_length=NOTE_MAX)]


class PurchaseEntryIn(BaseModel):
    """The price is optional, and is either the unit price or the total paid."""

    quantity: QuantityIn
    unit_price: UnitPriceIn | None = None
    total_paid: TotalIn | None = None
    purchased_on: date | None = None  # today, when omitted
    supplier: Supplier | None = None
    note: Note | None = None

    @field_validator("purchased_on")
    @classmethod
    def _plausible_date(cls, value: date | None) -> date | None:
        # One day of slack: the client may be ahead of UTC
        if value and not date(2000, 1, 1) <= value <= datetime.now(timezone.utc).date() + timedelta(days=1):
            raise ValueError("A data da compra não pode estar no futuro.")
        return value

    @model_validator(mode="after")
    def _single_price(self) -> Self:
        if self.unit_price is not None and self.total_paid is not None:
            raise ValueError("Informe o preço unitário ou o total pago, não os dois.")
        quantity = getattr(self, "quantity", None)
        if self.unit_price is not None and quantity and quantity * self.unit_price > MAX_TOTAL:
            raise ValueError("O total da compra passa do limite permitido.")
        return self


class PurchaseEntryCreate(PurchaseEntryIn):
    item_key: Annotated[str, Field(min_length=1, max_length=ITEM_KEY_MAX)]
    quantity: QuantityIn | None = None  # type: ignore[assignment]
    # Buys exactly what is missing; the server knows how much, even with two phones in use
    buy_remaining: bool = False

    @model_validator(mode="after")
    def _quantity_or_remaining(self) -> Self:
        if self.buy_remaining == (self.quantity is not None):
            raise ValueError("Informe a quantidade comprada ou peça o restante.")
        return self


class PurchaseItemUpdate(BaseModel):
    planned_unit_price: UnitPriceIn | None = None  # an explicit null clears it
    checked: bool = Field(default=None)


class PurchaseEntryOut(BaseModel):
    id: str
    quantity: Quantity
    unit_price: UnitPrice | None  # as informed
    total_paid: Money | None
    purchased_on: date
    supplier: str | None
    note: str | None


class PurchaseTotals(BaseModel):
    item_count: int
    done_count: int
    over_count: int  # items bought beyond the budget
    unpriced_count: int  # purchases without a price: the amount spent is higher than shown
    spent: Money
    planned_total: Money | None  # of the items with a planned price; None when there are none
    value_deviation: Money | None  # so far: positive means above what was planned


class PurchaseStageOut(PurchaseTotals):
    stage: ConstructionStage


class PurchaseItemOut(BaseModel):
    item_key: str
    stage: ConstructionStage
    material: str
    specification: str
    unit: str
    packaging_note: str | None
    in_budget: bool  # False: left the calculation, kept because of its purchases
    budgeted: Quantity
    purchased: Quantity
    remaining: Quantity
    excess: Quantity
    quantity_deviation: Quantity
    status: PurchaseStatus
    checked: bool
    done: bool
    planned_unit_price: UnitPrice | None
    planned_total: Money | None
    spent: Money
    unpriced_count: int
    value_deviation: Money | None
    entries: list[PurchaseEntryOut]


class BudgetChange(BaseModel):
    """Difference between the frozen budget and the current calculation."""

    item_key: str
    material: str
    unit: str
    budgeted: Quantity | None  # None: new in the calculation
    current: Quantity | None  # None: left the calculation


class PurchaseSummaryOut(BaseModel):
    project_id: str
    started_at: datetime | None = None  # None: purchases not started
    budgeted_at: datetime | None = None
    diverged: bool = False
    changes: list[BudgetChange] = []
    totals: PurchaseTotals | None = None
    stages: list[PurchaseStageOut] = []
    items: list[PurchaseItemOut] = []
