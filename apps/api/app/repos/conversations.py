from uuid import UUID

from supabase import Client

from app.models import Conversation, Message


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
    conv = (
        sb.table("conversations")
        .select("id")
        .eq("id", str(conversation_id))
        .eq("user_id", str(user_id))
        .maybe_single()
        .execute()
    )
    if not conv or not conv.data:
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
