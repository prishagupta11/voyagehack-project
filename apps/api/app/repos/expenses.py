from typing import Any
from uuid import UUID

from supabase import Client

from app.models import Expense, ExpenseCreate
from app.repos.trips import get_trip


def list_expenses(sb: Client, user_id: UUID, trip_id: UUID) -> list[Expense] | None:
    if not get_trip(sb, user_id, trip_id):
        return None
    resp = (
        sb.table("expenses")
        .select("*")
        .eq("trip_id", str(trip_id))
        .order("created_at", desc=True)
        .execute()
    )
    return [Expense.model_validate(r) for r in (resp.data or [])]


def create_expense(
    sb: Client, user_id: UUID, trip_id: UUID, data: ExpenseCreate
) -> Expense | None:
    if not get_trip(sb, user_id, trip_id):
        return None
    payload = data.model_dump(mode="json")
    payload["trip_id"] = str(trip_id)
    resp = sb.table("expenses").insert(payload).execute()
    return Expense.model_validate(resp.data[0])


def update_expense(
    sb: Client, user_id: UUID, trip_id: UUID, expense_id: UUID, fields: dict[str, Any]
) -> Expense | None:
    if not get_trip(sb, user_id, trip_id):
        return None
    resp = (
        sb.table("expenses")
        .update(fields)
        .eq("id", str(expense_id))
        .eq("trip_id", str(trip_id))
        .execute()
    )
    return Expense.model_validate(resp.data[0]) if resp and resp.data else None
