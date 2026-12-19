from typing import Any
from uuid import UUID

from supabase import Client

from app.context import TripContext, derive_trip_title
from app.models import Trip, TripCreate, TripStatus


def list_trips(sb: Client, user_id: UUID) -> list[Trip]:
    resp = sb.table("trips").select("*").eq("user_id", str(user_id)).execute()
    return [Trip.model_validate(row) for row in (resp.data or [])]


def get_trip(sb: Client, user_id: UUID, trip_id: UUID) -> Trip | None:
    resp = (
        sb.table("trips")
        .select("*")
        .eq("id", str(trip_id))
        .eq("user_id", str(user_id))
        .maybe_single()
        .execute()
    )
    return Trip.model_validate(resp.data) if resp and resp.data else None


def create_trip(sb: Client, user_id: UUID, data: TripCreate) -> Trip:
    payload = data.model_dump(mode="json")
    payload["user_id"] = str(user_id)
    resp = sb.table("trips").insert(payload).execute()
    return Trip.model_validate(resp.data[0])


def update_trip_status(sb: Client, user_id: UUID, trip_id: UUID, status: TripStatus) -> Trip | None:
    return update_trip_fields(sb, user_id, trip_id, {"status": status})


def update_trip_fields(
    sb: Client, user_id: UUID, trip_id: UUID, fields: dict[str, Any]
) -> Trip | None:
    if not get_trip(sb, user_id, trip_id):
        return None
    resp = (
        sb.table("trips")
        .update(fields)
        .eq("id", str(trip_id))
        .eq("user_id", str(user_id))
        .execute()
    )
    return Trip.model_validate(resp.data[0]) if resp and resp.data else None


def load_trip_context(trip: Trip) -> TripContext:
    """Parse TripContext from trip.context, backfilling from legacy columns if empty."""
    if trip.context:
        return TripContext.model_validate(trip.context)
    seed: dict[str, Any] = {}
    if trip.destination and trip.destination.lower() != "undecided":
        seed["destination"] = trip.destination
    if trip.start_date:
        seed["start_date"] = trip.start_date
    if trip.end_date:
        seed["end_date"] = trip.end_date
    if trip.travellers and trip.travellers != 1:
        seed["travellers"] = {"adults": trip.travellers, "children": 0}
    if (trip.budget_total is not None and trip.budget_total > 0) or trip.currency:
        seed["budget"] = {
            "amount": trip.budget_total if (trip.budget_total is not None and trip.budget_total > 0) else None,
            "currency": trip.currency or "INR",
        }
    return TripContext.model_validate(seed)


def save_trip_context(
    sb: Client,
    user_id: UUID,
    trip_id: UUID,
    ctx: TripContext,
    changes: list[dict[str, Any]],
    message_id: UUID | None = None,
) -> Trip | None:
    """Persist TripContext, sync summary columns + smart title, and audit history."""
    trip = get_trip(sb, user_id, trip_id)
    if not trip:
        return None
    current_version = int((trip.context or {}).get("version", 0))
    if not changes:
        if ctx.version != current_version:
            raise ValueError(f"Stale trip context version {ctx.version} (expected {current_version})")
        return trip
    if ctx.version != current_version + 1:
        raise ValueError(f"Stale trip context version {ctx.version} (expected {current_version + 1})")
    fields: dict[str, Any] = {
        "context": ctx.model_dump(mode="json"),
        "destination": ctx.destination or "Undecided",
        "start_date": ctx.start_date.isoformat() if ctx.start_date else None,
        "end_date": ctx.end_date.isoformat() if ctx.end_date else None,
        "travellers": max(1, ctx.travellers.adults + ctx.travellers.children),
        "budget_total": str(ctx.budget.amount) if ctx.budget.amount is not None else None,
        "currency": ctx.budget.currency,
    }
    changed_fields = {c["field"] for c in changes}
    if not trip.title_custom and changed_fields & {"origin", "destination"}:
        fields["title"] = derive_trip_title(ctx)
    if hasattr(sb, "rpc"):
        resp = sb.rpc(
            "save_trip_context_tx",
            {
                "p_trip_id": str(trip_id),
                "p_user_id": str(user_id),
                "p_expected_version": current_version,
                "p_fields": fields,
                "p_changes": changes,
                "p_message_id": str(message_id) if message_id else None,
            },
        ).execute()
        return Trip.model_validate(resp.data) if resp and resp.data else None
    updated = update_trip_fields(sb, user_id, trip_id, fields)
    if updated and changes:
        for ch in changes:
            sb.table("trip_context_history").insert(
                {
                    "trip_id": str(trip_id),
                    "field": ch["field"],
                    "old_value": ch["old"],
                    "new_value": ch["new"],
                    "message_id": str(message_id) if message_id else None,
                }
            ).execute()
    return updated
