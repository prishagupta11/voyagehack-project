import re
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field
from supabase import Client

from app.repos.bookings import get_booking, list_bookings


class TripBookingsInput(BaseModel):
    trip_id: str = Field(min_length=1)


class BookingIdInput(BaseModel):
    booking_id: str = Field(min_length=1)


class AnswerBookingQuestionInput(BaseModel):
    booking_id: str = Field(min_length=1)
    question: str = Field(min_length=1)


def list_bookings_tool(
    trip_id: str, sb: Client | None = None, user_id: UUID | None = None
) -> list[dict[str, Any]]:
    if not sb or not user_id:
        return []
    rows = list_bookings(sb, user_id, UUID(trip_id)) or []
    return [r.model_dump(mode="json") for r in rows]


def get_booking_tool(
    booking_id: str, sb: Client | None = None, user_id: UUID | None = None
) -> dict[str, Any]:
    if not sb or not user_id:
        raise ValueError("Database context required")
    row = get_booking(sb, user_id, UUID(booking_id))
    if not row:
        raise ValueError("Booking not found")
    return row.model_dump(mode="json")


def get_voucher_tool(
    booking_id: str, sb: Client | None = None, user_id: UUID | None = None
) -> dict[str, Any]:
    if not sb or not user_id:
        raise ValueError("Database context required")
    row = get_booking(sb, user_id, UUID(booking_id))
    if not row:
        raise ValueError("Booking not found")
    return {
        "booking_id": str(row.id),
        "provider_ref": row.provider_ref,
        "status": row.status,
        "voucher": row.voucher,
        "policy": row.policy,
    }


def answer_booking_question(
    booking_id: str,
    question: str,
    sb: Client | None = None,
    user_id: UUID | None = None,
) -> dict[str, Any]:
    """Answer a question strictly from stored booking and policy JSON."""
    if not sb or not user_id:
        raise ValueError("Database context required")
    row = get_booking(sb, user_id, UUID(booking_id))
    if not row:
        raise ValueError("Booking not found")

    q = question.lower()
    if any(k in q for k in ("cancel", "refund", "penalty", "policy")):
        desc = row.policy.get("description")
        if desc:
            return {"answer": str(desc), "source": "booking_policy"}
    if any(k in q for k in ("confirm", "reference", "pnr", "code")) or re.search(r"\bref\b", q):
        return {"answer": f"Confirmation reference: {row.provider_ref}", "source": "booking"}
    if any(k in q for k in ("price", "cost", "total", "paid", "amount")):
        return {"answer": f"{row.price} {row.currency}", "source": "booking"}
    if "status" in q:
        return {"answer": f"Booking status is {row.status}", "source": "booking"}
    if "traveller" in q or "guest" in q or "name" in q:
        name = row.voucher.get("traveller_name")
        if name:
            return {"answer": f"Traveller: {name}", "source": "voucher"}
    return {"answer": "That detail is not in your booking details.", "source": "booking"}
