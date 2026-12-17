from decimal import Decimal
from typing import Any, Literal, Protocol, runtime_checkable

from pydantic import BaseModel, Field

PolicyKind = Literal["free_until", "partial", "none"]
OfferCategory = Literal["flight", "hotel", "transfer", "activity"]


class CancellationPolicy(BaseModel):
    kind: PolicyKind
    free_until_days: int = 0
    refund_ratio: Decimal = Field(default=Decimal("1.0"), ge=0, le=1)
    description: str


class TravelOffer(BaseModel):
    id: str
    category: OfferCategory
    destination: str
    title: str
    origin: str | None = None
    price: Decimal
    currency: str = "INR"
    policy: CancellationPolicy
    details: dict[str, Any] = Field(default_factory=dict)
    source: Literal["simulated"] = "simulated"


class QuoteResult(BaseModel):
    offer_id: str
    available: bool
    price: Decimal
    currency: str
    price_changed: bool = False
    reason: str | None = None
    source: Literal["simulated"] = "simulated"


class TravellerInfo(BaseModel):
    name: str = Field(min_length=1)
    email: str = Field(min_length=3)
    phone: str | None = None


class ProviderBooking(BaseModel):
    provider_ref: str
    offer_id: str
    category: OfferCategory
    title: str
    status: Literal["confirmed", "cancelled", "modified"]
    price: Decimal
    currency: str
    traveller: TravellerInfo
    policy: CancellationPolicy
    voucher: dict[str, Any] = Field(default_factory=dict)
    source: Literal["simulated"] = "simulated"


class CancelResult(BaseModel):
    provider_ref: str
    status: Literal["cancelled"] = "cancelled"
    refund_amount: Decimal
    penalty_amount: Decimal
    currency: str
    policy_applied: str
    source: Literal["simulated"] = "simulated"


class DisruptionAlert(BaseModel):
    provider_ref: str
    severity: Literal["none", "minor", "major"]
    message: str
    source: Literal["simulated"] = "simulated"


@runtime_checkable
class TravelProvider(Protocol):
    """Protocol for travel inventory, quoting, booking, and disruption handling."""

    def search_flights(
        self, origin: str, destination: str, depart_date: str, travellers: int = 1
    ) -> list[TravelOffer]: ...

    def search_hotels(
        self, destination: str, check_in: str, check_out: str, guests: int = 1
    ) -> list[TravelOffer]: ...

    def search_transfers(self, destination: str, kind: str | None = None) -> list[TravelOffer]: ...

    def search_activities(self, destination: str, interest: str | None = None) -> list[TravelOffer]: ...

    def get_quote(self, offer_id: str) -> QuoteResult: ...

    def book(self, offer_id: str, traveller: TravellerInfo) -> ProviderBooking: ...

    def get_booking(self, ref: str) -> ProviderBooking: ...

    def cancel(self, ref: str) -> CancelResult: ...

    def modify(self, ref: str, changes: dict[str, Any]) -> ProviderBooking: ...

    def alternatives(self, ref: str) -> list[TravelOffer]: ...

    def get_disruptions(self, ref: str) -> list[DisruptionAlert]: ...
