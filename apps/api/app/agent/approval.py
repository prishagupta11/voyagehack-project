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
from app.repos.trip_items import create_trip_item, get_trip_item, update_trip_item_status
from app.repos.trips import get_trip, update_trip_status
from app.tools.travel_provider import TravelProvider, TravellerInfo

CONSEQUENTIAL_TOOLS = frozenset(
    {"book_trip", "cancel_booking", "modify_booking", "rebook", "apply_itinerary_change"}
)

APPROVAL_TOOL_DECLARATIONS: list[dict[str, Any]] = [
    {
        "name": "book_trip",
        "description": "Propose booking one or more travel offers (requires user approval before execution).",
        "parameters": {
            "type": "object",
            "properties": {
                "trip_id": {"type": "string"},
                "offer_id": {"type": "string"},
                "items": {"type": "array", "items": {"type": "object"}},
                "traveller_name": {"type": "string"},
                "traveller_email": {"type": "string"},
            },
            "required": ["trip_id", "traveller_name", "traveller_email"],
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
        TravellerInfo(
            name=_require_str(args, "traveller_name"),
            email=_require_str(args, "traveller_email"),
        )
        raw_items = args.get("items")
        book_items = (
            raw_items
            if isinstance(raw_items, list) and raw_items
            else [{"offer_id": _require_str(args, "offer_id")}]
        )
        quoted_items: list[dict[str, Any]] = []
        total = Decimal("0.00")
        currency: str | None = None
        parts: list[str] = []
        for entry in book_items:
            oid = _require_str(entry, "offer_id")
            raw_item_id = entry.get("item_id")
            if raw_item_id is not None and not get_trip_item(sb, trip_id, UUID(str(raw_item_id))):
                raise ValueError(f"Item {raw_item_id} does not belong to trip")
            quote = provider.get_quote(oid)
            if not quote.available:
                raise ValueError(f"Offer {oid} unavailable: {quote.reason}")
            if currency is not None and quote.currency != currency:
                raise ValueError("Mixed currencies in a single booking proposal are not supported")
            total += quote.price
            currency = quote.currency
            quoted_items.append(
                {
                    "offer_id": oid,
                    "item_id": str(raw_item_id) if raw_item_id else None,
                    "quoted_price": str(quote.price),
                    "currency": quote.currency,
                }
            )
            parts.append(f"{oid} ({quote.price} {quote.currency})")
        payload["items"] = quoted_items
        payload["quoted_price"] = str(total)
        payload["currency"] = currency or "INR"
        summary = f"Book {', '.join(parts)} — total {total} {payload['currency']} (simulated)"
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
        if claimed.kind == "rebook":
            _check_quote_threshold(provider, p["new_offer_id"], Decimal(str(p["quoted_price"])))
            completed_steps.append("quote_checked")
        elif claimed.kind == "book_trip":
            book_items = p.get("items") or [{"offer_id": p["offer_id"], "quoted_price": p["quoted_price"]}]
            for entry in book_items:
                _check_quote_threshold(provider, entry["offer_id"], Decimal(str(entry["quoted_price"])))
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
        book_items = p.get("items") or [{"offer_id": p["offer_id"], "item_id": p.get("item_id")}]
        prior_item_statuses: list[tuple[UUID, Any]] = []
        for entry in book_items:
            if entry.get("item_id"):
                item_uuid = UUID(str(entry["item_id"]))
                existing_item = get_trip_item(sb, action.trip_id, item_uuid)
                if not existing_item:
                    raise ValueError(f"Item {item_uuid} does not belong to trip")
                prior_item_statuses.append((item_uuid, existing_item.status))

        booked: list[list[Any]] = []  # [provider_ref, saved_row_or_None]
        confirmed_items: list[tuple[UUID, Any]] = []
        try:
            for entry in book_items:
                oid = entry["offer_id"]
                pb = provider.book(oid, traveller)
                rec: list[Any] = [pb.provider_ref, None]
                booked.append(rec)
                item_uuid = UUID(str(entry["item_id"])) if entry.get("item_id") else None
                voucher = {
                    **pb.voucher,
                    "title": pb.title,
                    "traveller_name": traveller.name,
                    "traveller_email": traveller.email,
                }
                row = create_booking(
                    sb,
                    user_id,
                    action.trip_id,
                    item_uuid,
                    "mock",
                    pb.provider_ref,
                    pb.status,
                    pb.price,
                    pb.currency,
                    voucher,
                    pb.policy.model_dump(mode="json"),
                )
                if not row:
                    raise ValueError(f"Failed to persist booking for {pb.provider_ref}")
                rec[1] = row
            for item_uuid, prev_status in prior_item_statuses:
                update_trip_item_status(sb, action.trip_id, item_uuid, "confirmed")
                confirmed_items.append((item_uuid, prev_status))
            update_trip_status(sb, user_id, action.trip_id, "booked")
            completed_steps.append("all_items_booked")
            return {"bookings": [r[1].model_dump(mode="json") for r in booked]}
        except Exception as exc:
            cancel_errors: list[str] = []
            for ref, row in booked:
                try:
                    provider.cancel(ref)
                except Exception as cancel_exc:
                    cancel_errors.append(f"{ref}: {cancel_exc}")
                    continue
                if row:
                    try:
                        update_booking_status(sb, row.id, "cancelled")
                    except Exception as db_exc:
                        cancel_errors.append(f"{ref} db: {db_exc}")
            for item_uuid, prev_status in confirmed_items:
                try:
                    update_trip_item_status(sb, action.trip_id, item_uuid, prev_status)
                except Exception as item_exc:
                    cancel_errors.append(f"item {item_uuid}: {item_exc}")
            completed_steps.append("rollback_incomplete" if cancel_errors else "rolled_back")
            if cancel_errors:
                raise ValueError(
                    f"Booking failed ({exc}); rollback incomplete: {'; '.join(cancel_errors)}"
                ) from exc
            raise ValueError(f"Booking failed and was rolled back: {exc}") from exc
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
