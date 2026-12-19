from datetime import datetime, timezone
from decimal import Decimal
import html
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from supabase import Client

from app.agent.approval import propose_action
from app.auth import get_current_user_id
from app.db import get_supabase
from app.models import (
    Booking,
    Expense,
    ExpenseCategory,
    ExpenseCreate,
    ShortlistCreate,
    ShortlistItem,
    TripItem,
    TripItemCreate,
)
from app.repos.bookings import create_booking, list_bookings
from app.repos.expenses import create_expense, list_expenses, update_expense
from app.repos.shortlist import (
    add_shortlist,
    delete_shortlist_item,
    get_shortlist_item,
    list_shortlist,
    update_shortlist_snapshot,
)
from app.repos.trip_items import (
    delete_trip_item,
    get_trip_item,
    list_trip_items,
    create_trip_item,
    update_trip_item_fields,
)
from app.repos.trips import get_trip
from app.tools import maps
from app.tools.maps_models import LatLng
from app.tools.registry import get_default_provider

router = APIRouter(prefix="/api/trips/{trip_id}", tags=["trip-management"])


class ItemPatch(BaseModel):
    day_index: int | None = Field(default=None, ge=0)
    order_index: int | None = Field(default=None, ge=0)
    start_time: datetime | None = None
    end_time: datetime | None = None


class SearchAddPlace(BaseModel):
    query: str = Field(min_length=1, max_length=200)
    day_index: int = Field(default=0, ge=0)
    lat: float | None = None
    lng: float | None = None


class ReplanRequest(BaseModel):
    reason: str = Field(default="Regenerate itinerary after schedule or budget update", min_length=1)
    days_delta: int = 1


class ExpensePatch(BaseModel):
    category: ExpenseCategory | None = None
    amount: Decimal | None = Field(default=None, ge=0)
    note: str | None = Field(default=None, max_length=300)
    kind: str | None = None


class ExternalBookingCreate(BaseModel):
    provider: str = Field(min_length=1, max_length=100)
    confirmation_number: str = Field(min_length=1, max_length=100)
    title: str = Field(default="External Booking", min_length=1, max_length=200)
    price: Decimal = Field(ge=0)
    currency: str = Field(default="INR", min_length=3, max_length=3)
    dates: str = Field(default="", max_length=100)
    provider_url: str | None = None


def _recompute_day_legs_and_warnings(
    sb: Client, user_id: UUID, trip_id: UUID
) -> tuple[list[TripItem], list[str]]:
    items = list_trip_items(sb, user_id, trip_id) or []
    by_day: dict[int, list[TripItem]] = {}
    for it in items:
        by_day.setdefault(it.day_index, []).append(it)

    warnings: list[str] = []
    for day, day_items in sorted(by_day.items()):
        day_items.sort(key=lambda x: x.order_index)
        coords = [(i, it) for i, it in enumerate(day_items) if it.lat is not None and it.lng is not None]
        leg_minutes: dict[int, int] = {}
        if len(coords) >= 2:
            try:
                pts = [LatLng(lat=it.lat, lng=it.lng) for _, it in coords]  # type: ignore[arg-type]
                mat = maps.route_matrix(pts, pts, mode="DRIVE")
                for pos in range(1, len(coords)):
                    prev_idx = pos - 1
                    cell = next((c for c in mat.cells if c.origin_index == prev_idx and c.destination_index == pos), None)
                    if cell:
                        leg_minutes[coords[pos][0]] = max(0, round(cell.duration_seconds / 60))
            except Exception:
                pass

        for idx, it in enumerate(day_items):
            details = dict(it.details or {})
            new_leg = leg_minutes.get(idx, 0)
            if it.order_index != idx or details.get("travel_minutes_from_prev") != new_leg:
                details["travel_minutes_from_prev"] = new_leg
                update_trip_item_fields(sb, trip_id, it.id, {"order_index": idx, "details": details})

        timed = [it for it in day_items if it.start_time and it.end_time]
        timed.sort(key=lambda x: x.start_time)  # type: ignore[arg-type, return-value]
        for a, b in zip(timed, timed[1:]):
            if b.start_time < a.end_time:  # type: ignore[operator]
                warnings.append(
                    f"Day {day + 1}: '{a.details.get('title', a.type)}' overlaps with '{b.details.get('title', b.type)}'"
                )
        for it in day_items:
            if it.details.get("closed_on_day"):
                warnings.append(f"Day {day + 1}: '{it.details.get('title', it.type)}' has an opening-hours conflict")

    return list_trip_items(sb, user_id, trip_id) or [], warnings


@router.patch("/items/{item_id}")
def patch_itinerary_item(
    trip_id: UUID,
    item_id: UUID,
    body: ItemPatch,
    user_id: UUID = Depends(get_current_user_id),
    sb: Client = Depends(get_supabase),
) -> dict[str, Any]:
    if not get_trip(sb, user_id, trip_id) or not get_trip_item(sb, trip_id, item_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found")
    updates = body.model_dump(exclude_unset=True)
    if updates:
        if "start_time" in updates and updates["start_time"]:
            updates["start_time"] = updates["start_time"].isoformat()
        if "end_time" in updates and updates["end_time"]:
            updates["end_time"] = updates["end_time"].isoformat()
        update_trip_item_fields(sb, trip_id, item_id, updates)
    items, warnings = _recompute_day_legs_and_warnings(sb, user_id, trip_id)
    return {"items": [i.model_dump(mode="json") for i in items], "warnings": warnings}


@router.delete("/items/{item_id}")
def remove_itinerary_item(
    trip_id: UUID,
    item_id: UUID,
    user_id: UUID = Depends(get_current_user_id),
    sb: Client = Depends(get_supabase),
) -> dict[str, Any]:
    if not get_trip(sb, user_id, trip_id) or not get_trip_item(sb, trip_id, item_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not found")
    delete_trip_item(sb, trip_id, item_id)
    items, warnings = _recompute_day_legs_and_warnings(sb, user_id, trip_id)
    return {"items": [i.model_dump(mode="json") for i in items], "warnings": warnings}


@router.post("/items/search-add", status_code=status.HTTP_201_CREATED)
def search_and_add_place(
    trip_id: UUID,
    body: SearchAddPlace,
    user_id: UUID = Depends(get_current_user_id),
    sb: Client = Depends(get_supabase),
) -> dict[str, Any]:
    trip = get_trip(sb, user_id, trip_id)
    if not trip:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trip not found")
    res = maps.search_places(body.query, lat=body.lat or 15.49, lng=body.lng or 73.82)
    existing = [i for i in (list_trip_items(sb, user_id, trip_id) or []) if i.day_index == body.day_index]
    top = res.places[0] if res.places else None
    item = create_trip_item(
        sb,
        user_id,
        trip_id,
        TripItemCreate(
            type="place",
            day_index=body.day_index,
            order_index=len(existing),
            place_id=top.place_id if top else None,
            lat=top.lat if top else body.lat,
            lng=top.lng if top else body.lng,
            currency=trip.currency,
            source="google" if res.source == "google" else "simulated",
            details={"title": top.name if top else body.query, "rating": top.rating if top else None},
        ),
    )
    items, warnings = _recompute_day_legs_and_warnings(sb, user_id, trip_id)
    return {"item": item.model_dump(mode="json") if item else None, "items": [i.model_dump(mode="json") for i in items], "warnings": warnings}


@router.get("/shortlist", response_model=list[ShortlistItem])
def get_trip_shortlist(
    trip_id: UUID,
    user_id: UUID = Depends(get_current_user_id),
    sb: Client = Depends(get_supabase),
) -> list[ShortlistItem]:
    items = list_shortlist(sb, user_id, trip_id)
    if items is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trip not found")
    return items


@router.post("/shortlist", response_model=ShortlistItem, status_code=status.HTTP_201_CREATED)
def post_trip_shortlist(
    trip_id: UUID,
    body: ShortlistCreate,
    user_id: UUID = Depends(get_current_user_id),
    sb: Client = Depends(get_supabase),
) -> ShortlistItem:
    snap = dict(body.snapshot)
    snap.setdefault("fetched_at", datetime.now(timezone.utc).isoformat())
    snap.setdefault("source", "simulated")
    item = add_shortlist(sb, user_id, trip_id, ShortlistCreate(kind=body.kind, snapshot=snap))
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trip not found")
    return item


@router.delete("/shortlist/{item_id}")
def remove_trip_shortlist(
    trip_id: UUID,
    item_id: UUID,
    user_id: UUID = Depends(get_current_user_id),
    sb: Client = Depends(get_supabase),
) -> dict[str, bool]:
    if not delete_shortlist_item(sb, user_id, trip_id, item_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trip not found")
    return {"deleted": True}


@router.post("/shortlist/{item_id}/refresh", response_model=ShortlistItem)
def refresh_shortlist_item(
    trip_id: UUID,
    item_id: UUID,
    user_id: UUID = Depends(get_current_user_id),
    sb: Client = Depends(get_supabase),
) -> ShortlistItem:
    item = get_shortlist_item(sb, user_id, trip_id, item_id)
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shortlist item not found")
    snap = dict(item.snapshot)
    snap["fetched_at"] = datetime.now(timezone.utc).isoformat()
    updated = update_shortlist_snapshot(sb, user_id, trip_id, item_id, snap)
    if not updated:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shortlist item not found")
    return updated


@router.post("/replan")
def replan_trip(
    trip_id: UUID,
    body: ReplanRequest,
    user_id: UUID = Depends(get_current_user_id),
    sb: Client = Depends(get_supabase),
) -> dict[str, Any]:
    if not get_trip(sb, user_id, trip_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trip not found")
    action, result = propose_action(
        sb,
        user_id,
        "propose_modification",
        {"trip_id": str(trip_id), "change": {"kind": "shift_dates", "days_delta": body.days_delta, "reason": body.reason}},
        get_default_provider(),
        default_trip_id=trip_id,
    )
    return {"pending_action": action.model_dump(mode="json"), "result": result}


@router.get("/expenses", response_model=list[Expense])
def get_trip_expenses(
    trip_id: UUID,
    user_id: UUID = Depends(get_current_user_id),
    sb: Client = Depends(get_supabase),
) -> list[Expense]:
    rows = list_expenses(sb, user_id, trip_id)
    if rows is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trip not found")
    return rows


@router.post("/expenses", response_model=Expense, status_code=status.HTTP_201_CREATED)
def post_trip_expense(
    trip_id: UUID,
    body: ExpenseCreate,
    user_id: UUID = Depends(get_current_user_id),
    sb: Client = Depends(get_supabase),
) -> Expense:
    row = create_expense(sb, user_id, trip_id, body)
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trip not found")
    return row


@router.patch("/expenses/{expense_id}", response_model=Expense)
def patch_trip_expense(
    trip_id: UUID,
    expense_id: UUID,
    body: ExpensePatch,
    user_id: UUID = Depends(get_current_user_id),
    sb: Client = Depends(get_supabase),
) -> Expense:
    fields = body.model_dump(exclude_unset=True)
    if "amount" in fields and fields["amount"] is not None:
        fields["amount"] = str(fields["amount"])
    row = update_expense(sb, user_id, trip_id, expense_id, fields)
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Expense not found")
    return row


@router.post("/bookings/external", response_model=Booking, status_code=status.HTTP_201_CREATED)
def record_external_booking(
    trip_id: UUID,
    body: ExternalBookingCreate,
    user_id: UUID = Depends(get_current_user_id),
    sb: Client = Depends(get_supabase),
) -> Booking:
    if not get_trip(sb, user_id, trip_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trip not found")
    return create_booking(
        sb,
        user_id,
        trip_id=trip_id,
        item_id=None,
        provider=body.provider,
        provider_ref=body.confirmation_number,
        status="confirmed_by_user",
        price=body.price,
        currency=body.currency,
        voucher={
            "title": body.title,
            "recorded_by_user": True,
            "dates": body.dates,
            "provider_url": body.provider_url,
        },
        policy={"description": "External booking recorded by traveller"},
    )


@router.get("/export", response_class=HTMLResponse)
def export_trip_summary(
    trip_id: UUID,
    user_id: UUID = Depends(get_current_user_id),
    sb: Client = Depends(get_supabase),
) -> HTMLResponse:
    trip = get_trip(sb, user_id, trip_id)
    if not trip:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trip not found")
    items = list_trip_items(sb, user_id, trip_id) or []
    bookings = list_bookings(sb, user_id, trip_id) or []
    expenses = list_expenses(sb, user_id, trip_id) or []
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    itin_rows = "".join(
        f"<li>Day {i.day_index + 1}: {html.escape(str(i.details.get('title', i.type)))} "
        f"<small>[{html.escape(i.source)}]</small></li>"
        for i in items
    ) or "<li>No itinerary items</li>"

    book_rows = "".join(
        f"<li>{html.escape(b.provider)} ({html.escape(b.provider_ref)}) — {b.price} {html.escape(b.currency)} "
        f"[{html.escape('Recorded by you' if b.status == 'confirmed_by_user' else b.status)}] "
        f"<small>fetched_at: {html.escape(b.created_at.isoformat())}</small></li>"
        for b in bookings
    ) or "<li>No bookings</li>"

    spent = sum((b.price for b in bookings if b.status != "cancelled"), Decimal("0.00")) + sum(
        (e.amount for e in expenses if e.kind == "spent"), Decimal("0.00")
    )
    page = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>{html.escape(trip.title)} — Summary</title>
  <style>
    body {{ font-family: system-ui, sans-serif; margin: 2rem; color: #0f172a; }}
    .badge {{ display: inline-block; background: #fef3c7; color: #b45309; padding: 2px 8px; border-radius: 999px; font-size: 12px; font-weight: 600; }}
    @media print {{ .no-print {{ display: none; }} body {{ margin: 0.5in; }} }}
  </style>
</head>
<body>
  <p class="no-print"><button onclick="window.print()">Print / Save as PDF</button></p>
  <h1>{html.escape(trip.title)}</h1>
  <p>Destination: {html.escape(trip.destination)} · Dates: {html.escape(str(trip.start_date or 'TBD'))} to {html.escape(str(trip.end_date or 'TBD'))}</p>
  <p><span class="badge">Simulated / Test data disclosures apply where labelled</span> · Generated {html.escape(now_iso)}</p>
  <h2>Itinerary</h2><ul>{itin_rows}</ul>
  <h2>Bookings</h2><ul>{book_rows}</ul>
  <h2>Budget</h2><p>Total Spent / Committed: {spent} {html.escape(trip.currency)}</p>
</body>
</html>"""
    return HTMLResponse(content=page)
