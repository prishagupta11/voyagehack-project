from decimal import Decimal
from typing import Any
from uuid import UUID

from supabase import Client

from app.models import Booking, BookingStatus
from app.repos.trips import get_trip


def list_bookings(sb: Client, user_id: UUID, trip_id: UUID) -> list[Booking] | None:
    if not get_trip(sb, user_id, trip_id):
        return None
    resp = (
        sb.table("bookings")
        .select("*")
        .eq("trip_id", str(trip_id))
        .order("created_at")
        .execute()
    )
    return [Booking.model_validate(row) for row in (resp.data or [])]


def get_booking(sb: Client, user_id: UUID, booking_id: UUID) -> Booking | None:
    resp = (
        sb.table("bookings")
        .select("*")
        .eq("id", str(booking_id))
        .maybe_single()
        .execute()
    )
    if not resp or not resp.data:
        return None
    booking = Booking.model_validate(resp.data)
    if not get_trip(sb, user_id, booking.trip_id):
        return None
    return booking


def get_booking_by_ref(sb: Client, user_id: UUID, trip_id: UUID, provider_ref: str) -> Booking | None:
    if not get_trip(sb, user_id, trip_id):
        return None
    resp = (
        sb.table("bookings")
        .select("*")
        .eq("trip_id", str(trip_id))
        .eq("provider_ref", provider_ref)
        .maybe_single()
        .execute()
    )
    return Booking.model_validate(resp.data) if resp and resp.data else None


def create_booking(
    sb: Client,
    user_id: UUID,
    trip_id: UUID,
    item_id: UUID | None,
    provider: str,
    provider_ref: str,
    status: BookingStatus,
    price: Decimal,
    currency: str,
    voucher: dict[str, Any],
    policy: dict[str, Any],
) -> Booking | None:
    if not get_trip(sb, user_id, trip_id):
        return None
    payload = {
        "trip_id": str(trip_id),
        "item_id": str(item_id) if item_id else None,
        "provider": provider,
        "provider_ref": provider_ref,
        "status": status,
        "price": str(price),
        "currency": currency,
        "voucher": voucher,
        "policy": policy,
    }
    resp = sb.table("bookings").insert(payload).execute()
    return Booking.model_validate(resp.data[0])


def update_booking_status(
    sb: Client, booking_id: UUID, status: BookingStatus, voucher: dict[str, Any] | None = None
) -> Booking:
    payload: dict[str, Any] = {"status": status}
    if voucher is not None:
        payload["voucher"] = voucher
    resp = sb.table("bookings").update(payload).eq("id", str(booking_id)).execute()
    return Booking.model_validate(resp.data[0])
