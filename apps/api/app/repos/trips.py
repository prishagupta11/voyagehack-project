from typing import Any
from uuid import UUID

from supabase import Client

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
