from typing import Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from supabase import Client

from app.agent.loop import run_agent_turn
from app.auth import get_current_user_id
from app.config import settings
from app.db import get_supabase
from app.repos.bookings import get_booking
from app.repos.conversations import create_conversation, get_conversation
from app.repos.trip_events import create_trip_event

router = APIRouter(prefix="/api/dev", tags=["dev"])

DisruptionKind = Literal["flight_delay", "flight_cancelled", "hotel_overbooked", "weather"]


class SimulateDisruptionRequest(BaseModel):
    booking_id: UUID
    kind: DisruptionKind
    conversation_id: UUID | None = None


@router.post("/simulate-disruption")
def simulate_disruption(
    body: SimulateDisruptionRequest,
    user_id: UUID = Depends(get_current_user_id),
    sb: Client = Depends(get_supabase),
) -> dict[str, Any]:
    if not settings.enable_dev_routes:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Dev endpoints disabled")

    booking = get_booking(sb, user_id, body.booking_id)
    if not booking:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Booking not found")

    if body.conversation_id:
        conv = get_conversation(sb, user_id, body.conversation_id)
        if not conv:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found")
        if conv.trip_id and conv.trip_id != booking.trip_id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Conversation belongs to a different trip",
            )
    else:
        conv = create_conversation(sb, user_id, trip_id=booking.trip_id)

    event = create_trip_event(
        sb,
        user_id,
        booking.trip_id,
        f"disruption_{body.kind}",
        {"booking_id": str(booking.id), "provider_ref": booking.provider_ref, "kind": body.kind},
    )

    sys_msg = (
        f"[SYSTEM DISRUPTION EVENT] kind={body.kind} booking_id={booking.id} "
        f"provider_ref={booking.provider_ref}. Explain what happened, downstream impacts, "
        "and propose a recovery plan."
    )
    events = list(run_agent_turn(sb, user_id, conv.id, booking.trip_id, sys_msg))
    return {
        "trip_event": event.model_dump(mode="json") if event else None,
        "conversation_id": str(conv.id),
        "agent_events": events,
    }
