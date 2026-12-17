from datetime import timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

from supabase import Client

from app.repos.bookings import get_booking
from app.repos.trip_items import list_trip_items
from app.repos.trips import get_trip
from app.tools.itinerary import build_itinerary
from app.tools.travel_provider import TravelProvider


def compute_modification_diff(
    sb: Client,
    user_id: UUID,
    trip_id: UUID,
    change: dict[str, Any],
    provider: TravelProvider,
) -> dict[str, Any]:
    """Compute a cascade diff over trip_items without mutating DB state."""
    trip = get_trip(sb, user_id, trip_id)
    if not trip:
        raise ValueError("Trip not found")
    items = list_trip_items(sb, user_id, trip_id) or []
    kind = change.get("kind")
    added: list[dict[str, Any]] = []
    removed: list[dict[str, Any]] = []
    changed: list[dict[str, Any]] = []
    unsatisfied: list[str] = []
    price_delta = Decimal("0.00")
    trip_updates: dict[str, Any] = {}

    if kind == "shift_dates":
        days_delta = int(change.get("days_delta", 0))
        if days_delta == 0:
            raise ValueError("days_delta must be non-zero for shift_dates")
        if trip.start_date:
            trip_updates["start_date"] = (trip.start_date + timedelta(days=days_delta)).isoformat()
        if trip.end_date:
            trip_updates["end_date"] = (trip.end_date + timedelta(days=days_delta)).isoformat()

        affected_days: set[int] = set()
        for item in items:
            if item.status == "cancelled":
                continue
            if item.type in ("flight", "hotel", "transfer"):
                before = {
                    "start_time": item.start_time.isoformat() if item.start_time else None,
                    "end_time": item.end_time.isoformat() if item.end_time else None,
                    "cost": str(item.cost) if item.cost is not None else None,
                }
                new_cost = item.cost
                offer_id = item.details.get("offer_id")
                if item.type in ("flight", "hotel") and offer_id:
                    quote = provider.get_quote(str(offer_id))
                    if not quote.available:
                        unsatisfied.append(f"{item.type} ({offer_id}): {quote.reason}")
                    else:
                        new_cost = quote.price
                        if item.cost is not None:
                            price_delta += new_cost - item.cost
                after = {
                    "start_time": (
                        (item.start_time + timedelta(days=days_delta)).isoformat()
                        if item.start_time
                        else None
                    ),
                    "end_time": (
                        (item.end_time + timedelta(days=days_delta)).isoformat()
                        if item.end_time
                        else None
                    ),
                    "cost": str(new_cost) if new_cost is not None else None,
                }
                changed.append(
                    {
                        "item_id": str(item.id),
                        "title": str(item.details.get("title") or item.type),
                        "before": before,
                        "after": after,
                        "independent": False,
                    }
                )
            elif item.type == "activity":
                affected_days.add(item.day_index)
                if item.cost is not None:
                    price_delta -= item.cost
                removed.append({"item_id": str(item.id), "title": str(item.details.get("title") or "activity")})

        if affected_days:
            new_start = trip_updates.get("start_date")
            rebuilt = build_itinerary(
                trip_id=str(trip_id),
                destination=trip.destination,
                num_days=max(affected_days) + 1,
                start_date=new_start,
            )
            for stop in rebuilt.items:
                if stop.day_index in affected_days and stop.type == "activity":
                    price_delta += stop.cost
                    added.append(
                        {
                            "type": stop.type,
                            "day_index": stop.day_index,
                            "order_index": stop.order_index,
                            "start_time": stop.start_time.isoformat(),
                            "end_time": stop.end_time.isoformat(),
                            "place_id": stop.place_id,
                            "lat": stop.lat,
                            "lng": stop.lng,
                            "cost": str(stop.cost),
                            "currency": stop.currency,
                            "source": stop.source,
                            "details": {
                                "title": stop.title,
                                "travel_minutes_from_prev": stop.travel_minutes_from_prev,
                            },
                            "independent": True,
                        }
                    )
    elif kind == "drop_activity":
        target_id = str(change.get("item_id") or "")
        match = next(
            (i for i in items if str(i.id) == target_id and i.type == "activity" and i.status != "cancelled"),
            None,
        )
        if not match:
            raise ValueError("Active activity item not found")
        removed.append({"item_id": str(match.id), "title": str(match.details.get("title") or match.type)})
        if match.cost is not None:
            price_delta -= match.cost
    elif kind == "add_activity":
        item_data = change.get("item")
        if not isinstance(item_data, dict):
            raise ValueError("item object is required for add_activity")
        added.append({**item_data, "independent": True})
        if item_data.get("cost") is not None:
            price_delta += Decimal(str(item_data["cost"]))
    elif kind == "change_hotel":
        hotel_item = next((i for i in items if i.type == "hotel" and i.status != "cancelled"), None)
        if not hotel_item:
            raise ValueError("No active hotel item to change")
        new_offer_id = str(change.get("offer_id") or "")
        quote = provider.get_quote(new_offer_id)
        if not quote.available:
            raise ValueError(f"Hotel {new_offer_id} unavailable: {quote.reason}")
        old_cost = hotel_item.cost if hotel_item.cost is not None else Decimal("0.00")
        price_delta += quote.price - old_cost
        changed.append(
            {
                "item_id": str(hotel_item.id),
                "title": str(hotel_item.details.get("title") or "hotel"),
                "before": {"cost": str(old_cost), "details": hotel_item.details},
                "after": {
                    "cost": str(quote.price),
                    "details": {**hotel_item.details, "offer_id": new_offer_id},
                },
                "independent": False,
            }
        )
    elif kind == "change_budget":
        new_budget = Decimal(str(change.get("budget_total")))
        trip_updates["budget_total"] = str(new_budget)
        changed.append(
            {
                "item_id": "trip-budget",
                "title": "Trip budget",
                "before": {"budget_total": str(trip.budget_total)},
                "after": {"budget_total": str(new_budget)},
                "independent": False,
            }
        )
    else:
        raise ValueError(f"Unsupported modification kind: {kind}")

    return {
        "kind": kind,
        "trip_updates": trip_updates,
        "added": added,
        "removed": removed,
        "changed": changed,
        "price_delta": str(price_delta.quantize(Decimal("0.01"))),
        "currency": trip.currency,
        "unsatisfied": unsatisfied,
    }


def compute_cancellation_plan(sb: Client, user_id: UUID, booking_id: UUID) -> dict[str, Any]:
    booking = get_booking(sb, user_id, booking_id)
    if not booking:
        raise ValueError("Booking not found")
    ratio = Decimal(str(booking.policy.get("refund_ratio", "0.0")))
    refund = (booking.price * ratio).quantize(Decimal("0.01"))
    penalty = (booking.price - refund).quantize(Decimal("0.01"))
    free_days = int(booking.policy.get("free_until_days", 0))
    deadline = (
        f"Free cancellation up to {free_days} day(s) before check-in/departure"
        if free_days > 0
        else str(booking.policy.get("description") or "See policy terms")
    )

    items = list_trip_items(sb, user_id, booking.trip_id) or []
    dependents = [
        {"item_id": str(i.id), "type": i.type, "title": str(i.details.get("title") or i.type)}
        for i in items
        if i.status != "cancelled" and i.type in ("transfer", "hotel") and i.day_index == 0
    ]
    return {
        "booking_id": str(booking.id),
        "trip_id": str(booking.trip_id),
        "provider_ref": booking.provider_ref,
        "refund_amount": str(refund),
        "penalty_amount": str(penalty),
        "currency": booking.currency,
        "deadline": deadline,
        "dependent_items": dependents,
    }


def compute_rebooking_options(
    sb: Client, user_id: UUID, booking_id: UUID, reason: str, provider: TravelProvider
) -> dict[str, Any]:
    booking = get_booking(sb, user_id, booking_id)
    if not booking:
        raise ValueError("Booking not found")
    alts = provider.alternatives(booking.provider_ref)
    ranked = sorted(
        alts,
        key=lambda o: (abs(o.price - booking.price), int(o.details.get("duration_min", 0))),
    )[:3]
    options = []
    for o in ranked:
        quote = provider.get_quote(o.id)
        if not quote.available:
            continue
        delta = (quote.price - booking.price).quantize(Decimal("0.01"))
        sign = "+" if delta > 0 else ""
        options.append(
            {
                "offer_id": o.id,
                "title": o.title,
                "price": str(quote.price),
                "currency": quote.currency,
                "price_delta": f"{sign}{delta}",
                "tradeoff": f"{sign}{delta} {quote.currency}; {o.policy.description}",
                "source": o.source,
            }
        )
    return {
        "booking_id": str(booking.id),
        "trip_id": str(booking.trip_id),
        "provider_ref": booking.provider_ref,
        "reason": reason,
        "options": options,
    }
