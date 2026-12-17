from typing import Any
from uuid import UUID

from supabase import Client

from app.models import Conversation, Message


def get_conversation(sb: Client, user_id: UUID, conversation_id: UUID) -> Conversation | None:
    resp = (
        sb.table("conversations")
        .select("*")
        .eq("id", str(conversation_id))
        .eq("user_id", str(user_id))
        .maybe_single()
        .execute()
    )
    return Conversation.model_validate(resp.data) if resp and resp.data else None


def create_conversation(sb: Client, user_id: UUID, trip_id: UUID | None = None) -> Conversation:
    payload: dict[str, Any] = {"user_id": str(user_id), "trip_id": str(trip_id) if trip_id else None}
    resp = sb.table("conversations").insert(payload).execute()
    return Conversation.model_validate(resp.data[0])


def list_conversations(
    sb: Client, user_id: UUID, limit: int = 100, offset: int = 0
) -> list[Conversation]:
    resp = (
        sb.table("conversations")
        .select("*")
        .eq("user_id", str(user_id))
        .order("created_at", desc=True)
        .range(offset, offset + limit - 1)
        .execute()
    )
    return [Conversation.model_validate(row) for row in (resp.data or [])]


def list_messages(
    sb: Client, user_id: UUID, conversation_id: UUID, limit: int = 200, offset: int = 0
) -> list[Message]:
    if not get_conversation(sb, user_id, conversation_id):
        return []
    resp = (
        sb.table("messages")
        .select("*")
        .eq("conversation_id", str(conversation_id))
        .order("created_at")
        .range(offset, offset + limit - 1)
        .execute()
    )
    return [Message.model_validate(row) for row in (resp.data or [])]


def list_recent_messages(
    sb: Client, user_id: UUID, conversation_id: UUID, limit: int = 10
) -> list[Message]:
    if not get_conversation(sb, user_id, conversation_id):
        return []
    resp = (
        sb.table("messages")
        .select("*")
        .eq("conversation_id", str(conversation_id))
        .order("created_at", desc=True)
        .range(0, limit - 1)
        .execute()
    )
    rows = [Message.model_validate(row) for row in (resp.data or [])]
    rows.reverse()
    return rows


def add_message(
    sb: Client,
    conversation_id: UUID,
    role: str,
    content: str,
    tool_calls: dict[str, Any] | list[Any] | None = None,
) -> Message:
    payload: dict[str, Any] = {
        "conversation_id": str(conversation_id),
        "role": role,
        "content": content,
        "tool_calls": tool_calls,
    }
    resp = sb.table("messages").insert(payload).execute()
    return Message.model_validate(resp.data[0])
