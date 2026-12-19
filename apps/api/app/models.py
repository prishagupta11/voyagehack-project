from datetime import date as DateType, datetime
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

TripStatus = Literal["draft", "planned", "booked", "completed", "cancelled"]
TripItemType = Literal["flight", "hotel", "transfer", "activity", "place"]
ItemSource = Literal["google", "simulated"]
TripItemStatus = Literal["proposed", "confirmed", "cancelled"]
BookingStatus = Literal["confirmed", "cancelled", "modified", "confirmed_by_user"]
PendingActionStatus = Literal["pending", "approved", "rejected", "expired", "failed"]
ExpenseCategory = Literal["transport", "stay", "food", "activity", "other"]
ExpenseKind = Literal["planned", "spent"]


class Profile(BaseModel):
    user_id: UUID
    display_name: str | None = None
    preferences: dict[str, Any] = Field(default_factory=dict)


class Conversation(BaseModel):
    id: UUID
    user_id: UUID
    trip_id: UUID | None = None
    created_at: datetime


class Message(BaseModel):
    id: UUID
    conversation_id: UUID
    role: str
    content: str
    tool_calls: dict[str, Any] | list[Any] | None = None
    created_at: datetime


class TripCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    destination: str = Field(min_length=1, max_length=200)
    start_date: DateType | None = None
    end_date: DateType | None = None
    travellers: int = Field(default=1, gt=0)
    budget_total: Decimal | None = None
    currency: str = Field(default="USD", min_length=3, max_length=3)
    status: TripStatus = "draft"


class Trip(TripCreate):
    id: UUID
    user_id: UUID
    context: dict[str, Any] = Field(default_factory=dict)
    title_custom: bool = False


class TripItemCreate(BaseModel):
    type: TripItemType
    day_index: int = Field(ge=0)
    order_index: int = Field(ge=0)
    start_time: datetime | None = None
    end_time: datetime | None = None
    place_id: str | None = None
    lat: float | None = None
    lng: float | None = None
    cost: Decimal | None = None
    currency: str = Field(default="USD", min_length=3, max_length=3)
    source: ItemSource
    details: dict[str, Any] = Field(default_factory=dict)
    status: TripItemStatus = "proposed"


class TripItem(TripItemCreate):
    id: UUID
    trip_id: UUID


class TripWithItems(Trip):
    items: list[TripItem] = Field(default_factory=list)


class Booking(BaseModel):
    id: UUID
    trip_id: UUID
    item_id: UUID | None = None
    provider: str
    provider_ref: str
    status: BookingStatus
    price: Decimal
    currency: str = Field(default="USD", min_length=3, max_length=3)
    voucher: dict[str, Any] = Field(default_factory=dict)
    policy: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class PendingAction(BaseModel):
    id: UUID
    trip_id: UUID
    kind: str
    summary: str
    payload: dict[str, Any] = Field(default_factory=dict)
    status: PendingActionStatus = "pending"
    expires_at: datetime
    created_at: datetime


class TripEvent(BaseModel):
    id: UUID
    trip_id: UUID
    kind: str
    detail: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class ShortlistCreate(BaseModel):
    kind: str = Field(min_length=1, max_length=40)
    snapshot: dict[str, Any] = Field(default_factory=dict)


class ShortlistItem(ShortlistCreate):
    id: UUID
    trip_id: UUID
    created_at: datetime


class ExpenseCreate(BaseModel):
    category: ExpenseCategory
    amount: Decimal = Field(ge=0)
    currency: str = Field(default="INR", min_length=3, max_length=3)
    note: str = Field(default="", max_length=300)
    date: DateType | None = None
    kind: ExpenseKind = "spent"


class Expense(ExpenseCreate):
    id: UUID
    trip_id: UUID
    created_at: datetime
