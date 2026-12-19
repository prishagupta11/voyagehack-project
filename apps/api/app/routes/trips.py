from decimal import Decimal
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from supabase import Client

from app.auth import get_current_user_id
from app.context import compute_missing_required, merge_trip_context
from app.db import get_supabase
from app.models import Trip, TripCreate, TripItem, TripItemCreate, TripWithItems
from app.repos.bookings import list_bookings
from app.repos.conversations import list_conversations, list_messages
from app.repos.expenses import list_expenses
from app.repos.shortlist import list_shortlist
from app.repos.trip_events import list_trip_events
from app.repos.trip_items import create_trip_item, list_trip_items
from app.repos.trips import (
    create_trip,
    get_trip,
    list_trips,
    load_trip_context,
    save_trip_context,
    update_trip_fields,
)

router = APIRouter(prefix="/api/trips", tags=["trips"])


class TripPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    context_patch: dict[str, Any] | None = None


@router.get("", response_model=list[Trip])
def get_trips(
    user_id: UUID = Depends(get_current_user_id),
    sb: Client = Depends(get_supabase),
) -> list[Trip]:
    return list_trips(sb, user_id)


@router.post("", response_model=Trip, status_code=status.HTTP_201_CREATED)
def post_trip(
    payload: TripCreate,
    user_id: UUID = Depends(get_current_user_id),
    sb: Client = Depends(get_supabase),
) -> Trip:
    return create_trip(sb, user_id, payload)


@router.get("/{trip_id}", response_model=TripWithItems)
def get_trip_detail(
    trip_id: UUID,
    user_id: UUID = Depends(get_current_user_id),
    sb: Client = Depends(get_supabase),
) -> TripWithItems:
    trip = get_trip(sb, user_id, trip_id)
    if not trip:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trip not found")
    items = list_trip_items(sb, user_id, trip_id) or []
    return TripWithItems(**trip.model_dump(), items=items)


@router.get("/{trip_id}/items", response_model=list[TripItem])
def get_items(
    trip_id: UUID,
    user_id: UUID = Depends(get_current_user_id),
    sb: Client = Depends(get_supabase),
) -> list[TripItem]:
    items = list_trip_items(sb, user_id, trip_id)
    if items is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trip not found")
    return items


@router.post("/{trip_id}/items", response_model=TripItem, status_code=status.HTTP_201_CREATED)
def post_item(
    trip_id: UUID,
    payload: TripItemCreate,
    user_id: UUID = Depends(get_current_user_id),
    sb: Client = Depends(get_supabase),
) -> TripItem:
    item = create_trip_item(sb, user_id, trip_id, payload)
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trip not found")
    return item


def _to_expense_cat(raw: str) -> str:
    return {
        "flight": "transport",
        "transfer": "transport",
        "hotel": "stay",
        "activity": "activity",
        "place": "activity",
    }.get(raw, "other")


def _build_dashboard(sb: Client, user_id: UUID, trip: Trip) -> dict[str, Any]:
    items = list_trip_items(sb, user_id, trip.id) or []
    bookings = list_bookings(sb, user_id, trip.id) or []
    events = list_trip_events(sb, user_id, trip.id) or []
    expenses = list_expenses(sb, user_id, trip.id) or []
    shortlist = list_shortlist(sb, user_id, trip.id) or []

    planned = Decimal("0.00")
    by_category: dict[str, Decimal] = {}
    for item in items:
        if item.status == "cancelled" or item.cost is None:
            continue
        planned += item.cost

    booked = Decimal("0.00")
    for b in bookings:
        if b.status == "cancelled":
            continue
        booked += b.price
        cat = _to_expense_cat(str(b.voucher.get("category") or "other"))
        by_category[cat] = by_category.get(cat, Decimal("0.00")) + b.price

    for exp in expenses:
        if exp.kind == "planned":
            planned += exp.amount
        else:
            booked += exp.amount
            by_category[exp.category] = by_category.get(exp.category, Decimal("0.00")) + exp.amount

    budget_total = trip.budget_total
    remaining = (budget_total - booked) if budget_total is not None else None
    over_budget = bool(budget_total is not None and booked > budget_total)

    return {
        "trip": trip.model_dump(mode="json"),
        "items": [i.model_dump(mode="json") for i in items],
        "bookings": [b.model_dump(mode="json") for b in bookings],
        "expenses": [e.model_dump(mode="json") for e in expenses],
        "shortlist": [s.model_dump(mode="json") for s in shortlist],
        "budget": {
            "budget_total": str(budget_total) if budget_total is not None else None,
            "planned": str(planned.quantize(Decimal("0.01"))),
            "booked": str(booked.quantize(Decimal("0.01"))),
            "remaining": str(remaining.quantize(Decimal("0.01"))) if remaining is not None else None,
            "over_budget": over_budget,
            "by_category": {k: str(v.quantize(Decimal("0.01"))) for k, v in by_category.items()},
            "currency": trip.currency,
        },
        "events": [e.model_dump(mode="json") for e in events[-10:]],
    }


@router.get("/{trip_id}/dashboard")
def get_trip_dashboard(
    trip_id: UUID,
    user_id: UUID = Depends(get_current_user_id),
    sb: Client = Depends(get_supabase),
) -> dict[str, Any]:
    trip = get_trip(sb, user_id, trip_id)
    if not trip:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trip not found")
    return _build_dashboard(sb, user_id, trip)


@router.get("/{trip_id}/state")
def get_trip_state(
    trip_id: UUID,
    user_id: UUID = Depends(get_current_user_id),
    sb: Client = Depends(get_supabase),
) -> dict[str, Any]:
    trip = get_trip(sb, user_id, trip_id)
    if not trip:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trip not found")
    ctx = load_trip_context(trip)
    convs = [c for c in list_conversations(sb, user_id) if c.trip_id == trip_id]
    conv = convs[0] if convs else None
    messages = list_messages(sb, user_id, conv.id) if conv else []
    dash = _build_dashboard(sb, user_id, trip)
    return {
        **dash,
        "context": ctx.model_dump(mode="json"),
        "missing_required": compute_missing_required(ctx),
        "conversation_id": str(conv.id) if conv else None,
        "messages": [m.model_dump(mode="json") for m in messages],
    }


@router.patch("/{trip_id}", response_model=Trip)
def patch_trip(
    trip_id: UUID,
    body: TripPatch,
    user_id: UUID = Depends(get_current_user_id),
    sb: Client = Depends(get_supabase),
) -> Trip:
    trip = get_trip(sb, user_id, trip_id)
    if not trip:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trip not found")
    updated = trip
    if body.title is not None:
        res = update_trip_fields(sb, user_id, trip_id, {"title": body.title.strip(), "title_custom": True})
        if res:
            updated = res
    if body.context_patch:
        try:
            ctx, changes = merge_trip_context(load_trip_context(updated), body.context_patch)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
        res = save_trip_context(sb, user_id, trip_id, ctx, changes)
        if res:
            updated = res
    return updated
