import json
import logging
from collections.abc import Iterator
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from supabase import Client
from typing import Any

from app.agent.loop import run_agent_turn
from app.auth import get_current_user_id
from app.config import settings
from app.db import get_supabase
from app.models import Conversation, Message, TripCreate
from app.reliability import chat_rate_limiter
from app.repos.conversations import (
    create_conversation,
    get_conversation,
    list_conversations,
    list_messages,
)
from app.repos.trips import create_trip, get_trip

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/chat", tags=["chat"])


class ChatRequest(BaseModel):
    conversation_id: UUID | None = None
    trip_id: UUID | None = None
    message: str = Field(min_length=1, max_length=4000)
    focus: dict[str, Any] | None = None


def _format_sse(event_type: str, data: dict) -> str:
    return f"event: {event_type}\ndata: {json.dumps(data, default=str)}\n\n"


@router.post("")
def chat_stream(
    body: ChatRequest,
    user_id: UUID = Depends(get_current_user_id),
    sb: Client = Depends(get_supabase),
) -> StreamingResponse:
    if not chat_rate_limiter.allow(str(user_id), limit=settings.chat_rate_limit_per_min):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded; please wait a moment",
        )
    if body.trip_id and not get_trip(sb, user_id, body.trip_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trip not found")

    if body.conversation_id:
        conv = get_conversation(sb, user_id, body.conversation_id)
        if not conv:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found"
            )
        if body.trip_id and conv.trip_id and body.trip_id != conv.trip_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="trip_id does not match conversation",
            )
        if body.trip_id and conv.trip_id is None:
            sb.table("conversations").update({"trip_id": str(body.trip_id)}).eq(
                "id", str(conv.id)
            ).eq("user_id", str(user_id)).execute()
        trip_id = body.trip_id or conv.trip_id
    else:
        trip_id = body.trip_id
        if trip_id is None:
            new_trip = create_trip(
                sb,
                user_id,
                TripCreate(title="New trip", destination="Undecided", currency="INR"),
            )
            trip_id = new_trip.id
        conv = create_conversation(sb, user_id, trip_id=trip_id)

    def event_stream() -> Iterator[str]:
        sent_done = False
        try:
            for ev in run_agent_turn(sb, user_id, conv.id, trip_id, body.message, focus=body.focus):
                if ev["type"] == "done":
                    sent_done = True
                yield _format_sse(ev["type"], ev["data"])
        except Exception:
            logger.exception("Agent turn failed for conversation %s", conv.id)
            yield _format_sse("error", {"message": "Agent turn failed"})
            if not sent_done:
                yield _format_sse("done", {"conversation_id": str(conv.id)})

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/conversations", response_model=list[Conversation])
def get_conversations(
    user_id: UUID = Depends(get_current_user_id),
    sb: Client = Depends(get_supabase),
) -> list[Conversation]:
    return list_conversations(sb, user_id)


@router.get("/conversations/{conversation_id}/messages", response_model=list[Message])
def get_conversation_messages(
    conversation_id: UUID,
    user_id: UUID = Depends(get_current_user_id),
    sb: Client = Depends(get_supabase),
) -> list[Message]:
    if not get_conversation(sb, user_id, conversation_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found")
    return list_messages(sb, user_id, conversation_id)
