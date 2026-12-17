from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any
from uuid import UUID

from fastapi import HTTPException, status
from supabase import Client

from app.models import PendingAction, TripItemCreate
from app.repos.bookings import create_booking, get_booking_by_ref, update_booking_status
from app.repos.pending_actions import (
    claim_pending_action,
    create_pending_action,
    get_pending_action,
    update_pending_action_status,
)
from app.repos.trip_events import create_trip_event
from app.repos.trip_items import create_trip_item
from app.repos.trips import get_trip
from app.tools.travel_provider import TravelProvider, TravellerInfo

CONSEQUENTIAL_TOOLS = frozenset(
    {"book_trip", "cancel_booking", "modify_booking", "rebook", "apply_itinerary_change"}
)

APPROVAL_TOOL_DECLARATIONS: list[dict[str, Any]] = [
    {
        "name": "book_trip",
        "description": "Propose booking a travel offer (requires user approval before execution).",
        "parameters": {
            "type": "object",
            "properties": {
                "trip_id": {"type": "string"},
                "offer_id": {"type": "string"},
                "traveller_name": {"type": "string"},
                "traveller_email": {"type": "string"},
            },
            "required": ["trip_id", "offer_id", "traveller_name", "traveller_email"],
        },
    },
    {
        "name": "cancel_booking",
        "description": "Propose cancelling an existing booking (requires user approval).",
        "parameters": {
            "type": "object",
            "properties": {"trip_id": {"type": "string"}, "provider_ref": {"type": "string"}},
            "required": ["trip_id", "provider_ref"],
        },
    },
    {
        "name": "modify_booking",
        "description": "Propose modifying an existing booking (requires user approval).",
        "parameters": {
            "type": "object",
            "properties": {
                "trip_id": {"type": "string"},
                "provider_ref": {"type": "string"},
                "changes": {"type": "object"},
            },
            "required": ["trip_id", "provider_ref", "changes"],
        },
    },
    {
        "name": "rebook",
        "description": "Propose cancelling an existing booking and booking a replacement offer.",
        "parameters": {
            "type": "object",
            "properties": {
                "trip_id": {"type": "string"},
                "provider_ref": {"type": "string"},
                "new_offer_id": {"type": "string"},
                "traveller_name": {"type": "string"},
                "traveller_email": {"type": "string"},
            },
            "required": [
                "trip_id",
                "provider_ref",
                "new_offer_id",
                "traveller_name",
                "traveller_email",
            ],
        },
    },
    {
        "name": "apply_itinerary_change",
        "description": "Propose adding or updating trip items on the itinerary (requires user approval).",
        "parameters": {
            "type": "object",
            "properties": {
                "trip_id": {"type": "string"},
                "items": {"type": "array", "items": {"type": "object"}},
            },
            "required": ["trip_id", "items"],
        },
    },
]


def _parse_trip_id(raw_trip_id: Any, fallback_trip_id: UUID | None) -> UUID:
    val = raw_trip_id or (str(fallback_trip_id) if fallback_trip_id else None)
    if not val:
        raise ValueError("trip_id is required for consequential actions")
    return UUID(str(val))


def _require_str(args: dict[str, Any], key: str) -> str:
    val = args.get(key)
    if not isinstance(val, str) or not val.strip():
        raise ValueError(f"{key} is required")
    return val.strip()


def propose_action(
    sb: Client,
    user_id: UUID,
    kind: str,
    args: dict[str, Any],
    provider: TravelProvider,
    default_trip_id: UUID | None = None,
) -> tuple[PendingAction, dict[str, Any]]:
    """Validate consequential tool call, quote if needed, and write pending_actions."""
    trip_id = _parse_trip_id(args.get("trip_id"), default_trip_id)
    if not get_trip(sb, user_id, trip_id):
        raise ValueError("Trip not found or not owned by user")

    payload: dict[str, Any] = {**args, "trip_id": str(trip_id)}
    if kind == "book_trip":
        offer_id = _require_str(args, "offer_id")
        TravellerInfo(
            name=_require_str(args, "traveller_name"),
            email=_require_str(args, "traveller_email"),
        )
        quote = provider.get_quote(offer_id)
        if not quote.available:
            raise ValueError(f"Offer unavailable: {quote.reason}")
        payload["quoted_price"] = str(quote.price)
        payload["currency"] = quote.currency
        summary = f"Book {offer_id} for {quote.price} {quote.currency} (simulated)"
    elif kind == "cancel_booking":
        ref = _require_str(args, "provider_ref")
        booking = get_booking_by_ref(sb, user_id, trip_id, ref)
        if not booking:
            raise ValueError("Booking not found")
        ratio = Decimal(str(booking.policy.get("refund_ratio", "0.0")))
        refund = (booking.price * ratio).quantize(Decimal("0.01"))
        penalty = (booking.price - refund).quantize(Decimal("0.01"))
        summary = f"Cancel {ref}: refund {refund} {booking.currency}, penalty {penalty} {booking.currency}"
    elif kind == "modify_booking":
        ref = _require_str(args, "provider_ref")
        changes = args.get("changes")
        if not isinstance(changes, dict) or not changes:
            raise ValueError("changes must be a non-empty object")
        if not get_booking_by_ref(sb, user_id, trip_id, ref):
            raise ValueError("Booking not found")
        summary = f"Modify {ref}: {changes}"
    elif kind == "rebook":
        ref = _require_str(args, "provider_ref")
        new_offer_id = _require_str(args, "new_offer_id")
        TravellerInfo(
            name=_require_str(args, "traveller_name"),
            email=_require_str(args, "traveller_email"),
        )
        if not get_booking_by_ref(sb, user_id, trip_id, ref):
            raise ValueError("Booking not found")
        quote = provider.get_quote(new_offer_id)
        if not quote.available:
            raise ValueError(f"Replacement offer unavailable: {quote.reason}")
        payload["quoted_price"] = str(quote.price)
        payload["currency"] = quote.currency
        summary = f"Rebook {ref} to {new_offer_id} for {quote.price} {quote.currency} (simulated)"
    elif kind == "apply_itinerary_change":
        items = args.get("items")
        if not isinstance(items, list) or not items:
            raise ValueError("items must be a non-empty list")
        for raw_item in items:
            TripItemCreate.model_validate(raw_item)
        summary = f"Apply {len(items)} itinerary item(s) to trip"
    else:
        raise ValueError(f"Unsupported consequential action: {kind}")

    expires_at = datetime.now(timezone.utc) + timedelta(minutes=30)
    action = create_pending_action(sb, user_id, trip_id, kind, summary, payload, expires_at)
    if not action:
        raise ValueError("Failed to create pending action")
    return action, {"status": "awaiting_approval", "action_id": str(action.id), "summary": summary}


def _check_quote_threshold(
    provider: TravelProvider, offer_id: str, expected_price: Decimal
) -> None:
    quote = provider.get_quote(offer_id)
    if not quote.available:
        raise ValueError(f"Offer {offer_id} is no longer available: {quote.reason}")
    threshold = max(Decimal("1.00"), expected_price * Decimal("0.05"))
    if abs(quote.price - expected_price) > threshold:
        raise ValueError(
            f"Price changed from {expected_price} to {quote.price} {quote.currency}; aborted"
        )


def approve_action(
    sb: Client, user_id: UUID, action_id: UUID, provider: TravelProvider
) -> dict[str, Any]:
    """Atomically claim, verify, re-quote, execute, and audit-log a pending action."""
    action = get_pending_action(sb, user_id, action_id)
    if not action:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pending action not found")
    if action.status == "approved":
        return {"action": action, "idempotent": True}
    if action.status != "pending":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Action is already {action.status}",
        )
    if datetime.now(timezone.utc) > action.expires_at:
        expired = claim_pending_action(sb, action.id, "pending", "expired")
        if expired:
            create_trip_event(
                sb, user_id, action.trip_id, "action_expired", {"action_id": str(action.id)}
            )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Pending action expired at {action.expires_at.isoformat()}",
        )

    claimed = claim_pending_action(sb, action.id, "pending", "approved")
    if not claimed:
        latest = get_pending_action(sb, user_id, action.id)
        if latest and latest.status == "approved":
            return {"action": latest, "idempotent": True}
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Action already handled")

    p = claimed.payload
    completed_steps: list[str] = []
    try:
        if claimed.kind in ("book_trip", "rebook"):
            offer_id = p["offer_id"] if claimed.kind == "book_trip" else p["new_offer_id"]
            _check_quote_threshold(provider, offer_id, Decimal(str(p["quoted_price"])))
            completed_steps.append("quote_checked")
        result = _execute_payload(sb, user_id, claimed, provider, completed_steps)
    except Exception as exc:
        update_pending_action_status(sb, claimed.id, "failed")
        create_trip_event(
            sb,
            user_id,
            claimed.trip_id,
            "action_failed",
            {
                "action_id": str(claimed.id),
                "completed_steps": completed_steps,
                "reason": str(exc),
            },
        )
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc

    create_trip_event(
        sb, user_id, claimed.trip_id, f"{claimed.kind}_approved", {"action_id": str(claimed.id)}
    )
    return {"action": claimed, "result": result, "idempotent": False}


def _execute_payload(
    sb: Client,
    user_id: UUID,
    action: PendingAction,
    provider: TravelProvider,
    completed_steps: list[str],
) -> dict[str, Any]:
    p = action.payload
    if action.kind == "book_trip":
        traveller = TravellerInfo(name=p["traveller_name"], email=p["traveller_email"])
        pb = provider.book(p["offer_id"], traveller)
        completed_steps.append("provider_booked")
        row = create_booking(
            sb,
            user_id,
            action.trip_id,
            None,
            "mock",
            pb.provider_ref,
            pb.status,
            pb.price,
            pb.currency,
            pb.voucher,
            pb.policy.model_dump(mode="json"),
        )
        completed_steps.append("booking_saved")
        return row.model_dump(mode="json") if row else {}
    if action.kind == "cancel_booking":
        res = provider.cancel(p["provider_ref"])
        completed_steps.append("provider_cancelled")
        existing = get_booking_by_ref(sb, user_id, action.trip_id, p["provider_ref"])
        if existing:
            update_booking_status(sb, existing.id, "cancelled")
        return res.model_dump(mode="json")
    if action.kind == "modify_booking":
        pb = provider.modify(p["provider_ref"], p.get("changes", {}))
        completed_steps.append("provider_modified")
        existing = get_booking_by_ref(sb, user_id, action.trip_id, p["provider_ref"])
        if existing:
            update_booking_status(sb, existing.id, "modified", voucher=pb.voucher)
        return pb.model_dump(mode="json")
    if action.kind == "rebook":
        provider.cancel(p["provider_ref"])
        completed_steps.append("old_provider_cancelled")
        old = get_booking_by_ref(sb, user_id, action.trip_id, p["provider_ref"])
        if old:
            update_booking_status(sb, old.id, "cancelled")
        traveller = TravellerInfo(name=p["traveller_name"], email=p["traveller_email"])
        pb = provider.book(p["new_offer_id"], traveller)
        completed_steps.append("new_provider_booked")
        row = create_booking(
            sb,
            user_id,
            action.trip_id,
            None,
            "mock",
            pb.provider_ref,
            pb.status,
            pb.price,
            pb.currency,
            pb.voucher,
            pb.policy.model_dump(mode="json"),
        )
        completed_steps.append("new_booking_saved")
        return row.model_dump(mode="json") if row else {}
    if action.kind == "apply_itinerary_change":
        validated = [TripItemCreate.model_validate(item) for item in p.get("items", [])]
        created = []
        for item_data in validated:
            item = create_trip_item(sb, user_id, action.trip_id, item_data)
            if item:
                created.append(item.model_dump(mode="json"))
        completed_steps.append("items_created")
        return {"items": created}
    raise ValueError(f"Unsupported action kind: {action.kind}")


def reject_action(sb: Client, user_id: UUID, action_id: UUID) -> PendingAction:
    action = get_pending_action(sb, user_id, action_id)
    if not action:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pending action not found")
    if action.status == "rejected":
        return action
    claimed = claim_pending_action(sb, action.id, "pending", "rejected")
    if not claimed:
        latest = get_pending_action(sb, user_id, action.id)
        if latest and latest.status == "rejected":
            return latest
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Action already handled")
    create_trip_event(sb, user_id, claimed.trip_id, "action_rejected", {"action_id": str(claimed.id)})
    return claimed
