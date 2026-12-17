from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

CostCategory = Literal["flight", "hotel", "transfer", "activity", "place"]


class CostItem(BaseModel):
    category: CostCategory
    unit_cost: Decimal = Field(ge=0)
    per_traveller: bool = True
    quantity: int = Field(default=1, ge=1)


class EstimateTripCostInput(BaseModel):
    items: list[CostItem]
    travellers: int = Field(gt=0)
    budget_total: Decimal | None = Field(default=None, ge=0)
    currency: str = "INR"


class CostEstimate(BaseModel):
    breakdown: dict[str, Decimal]
    subtotal: Decimal
    contingency: Decimal
    total: Decimal
    currency: str
    budget_variance: Decimal | None = None


def estimate_trip_cost(
    items: list[CostItem],
    travellers: int,
    budget_total: Decimal | None = None,
    currency: str = "INR",
) -> CostEstimate:
    """Compute per-category breakdown, subtotal, 10% contingency, and budget variance."""
    req = EstimateTripCostInput(
        items=items,
        travellers=travellers,
        budget_total=budget_total,
        currency=currency,
    )
    breakdown: dict[str, Decimal] = {}
    subtotal = Decimal("0.00")
    for item in req.items:
        mult = req.travellers if item.per_traveller else 1
        line_cost = (item.unit_cost * item.quantity * mult).quantize(Decimal("0.01"))
        breakdown[item.category] = breakdown.get(item.category, Decimal("0.00")) + line_cost
        subtotal += line_cost

    contingency = (subtotal * Decimal("0.10")).quantize(Decimal("0.01"))
    total = (subtotal + contingency).quantize(Decimal("0.01"))
    variance = (req.budget_total - total).quantize(Decimal("0.01")) if req.budget_total is not None else None
    return CostEstimate(
        breakdown=breakdown,
        subtotal=subtotal,
        contingency=contingency,
        total=total,
        currency=req.currency,
        budget_variance=variance,
    )
