from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator

Vertical = Literal["flights", "hotels", "buses", "trains"]
AvailabilityStatus = Literal["available", "limited", "sold_out", "unknown"]
KNOWN_CURRENCIES = frozenset({"INR", "USD", "EUR", "GBP", "AED", "SGD", "THB"})


class Price(BaseModel):
    amount: Decimal = Field(gt=0)
    currency: str = Field(min_length=3, max_length=3)

    @field_validator("currency")
    @classmethod
    def check_known_currency(cls, v: str) -> str:
        code = v.strip().upper()
        if code not in KNOWN_CURRENCIES:
            raise ValueError(f"Unknown currency: {v}")
        return code


class Offer(BaseModel):
    id: str = Field(min_length=1)
    vertical: Vertical
    provider: str = Field(min_length=1)
    kind: Literal["offer", "listing"] = "offer"
    title: str = ""
    price: Price | None = None
    depart_at: datetime | None = None
    arrive_at: datetime | None = None
    duration_minutes: int | None = Field(default=None, ge=0)
    stops: int | None = Field(default=None, ge=0)
    rating: float | None = Field(default=None, ge=0, le=5)
    availability: AvailabilityStatus = "unknown"
    fetched_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    is_live: bool = False
    is_test_data: bool = False
    booking_url: str | None = None
    details: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def check_times_and_price(self) -> "Offer":
        if self.kind == "offer" and self.price is None:
            raise ValueError("price is required when kind='offer'")
        if self.depart_at and self.arrive_at and self.arrive_at < self.depart_at:
            raise ValueError("arrive_at cannot be before depart_at")
        return self


class SearchQuery(BaseModel):
    origin: str | None = None
    destination: str = Field(min_length=1)
    depart_date: str | None = None
    return_date: str | None = None
    check_in: str | None = None
    check_out: str | None = None
    travellers: int = Field(default=1, ge=1)
    refresh: bool = False


class ProviderError(BaseModel):
    provider: str
    message: str


class RedirectCard(BaseModel):
    provider: str
    vertical: Vertical
    title: str
    url: str
    verified: bool


class SearchResult(BaseModel):
    offers: list[Offer] = Field(default_factory=list)
    provider_errors: list[ProviderError] = Field(default_factory=list)
    redirect_cards: list[RedirectCard] = Field(default_factory=list)
    fetched_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    stale: bool = False
    cache_hit: bool = False
    dropped_invalid: int = 0
