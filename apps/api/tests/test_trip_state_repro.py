from datetime import datetime, timezone
from types import SimpleNamespace
from uuid import uuid4

from fastapi.testclient import TestClient

from app.db import get_supabase
from app.main import app

USER_ID = str(uuid4())


class FakeQuery:
    def __init__(self, rows: list[dict]) -> None:
        self._rows = rows
        self._filters: list[tuple[str, str]] = []
        self._single = False
        self._desc = False
        self._limit: int | None = None

    def select(self, *_a: object) -> "FakeQuery":
        return self

    def eq(self, col: str, val: str) -> "FakeQuery":
        self._filters.append((col, val))
        return self

    def order(self, *_a: object, desc: bool = False, **_kw: object) -> "FakeQuery":
        self._desc = desc
        return self

    def range(self, start: int, end: int) -> "FakeQuery":
        self._limit = end - start + 1
        return self

    def maybe_single(self) -> "FakeQuery":
        self._single = True
        return self

    def execute(self) -> SimpleNamespace:
        matched = [r for r in self._rows if all(str(r.get(c)) == str(v) for c, v in self._filters)]
        if self._desc:
            matched = list(reversed(matched))
        if self._limit is not None:
            matched = matched[: self._limit]
        if self._single:
            return SimpleNamespace(data=matched[0] if matched else None)
        return SimpleNamespace(data=matched)


class FakeAuth:
    def get_user(self, token: str) -> SimpleNamespace | None:
        return SimpleNamespace(user=SimpleNamespace(id=USER_ID)) if token == "tok" else None


class FakeSupabase:
    def __init__(self, trip_id: str, conv_id: str) -> None:
        now = datetime.now(timezone.utc).isoformat()
        self.tables: dict[str, list[dict]] = {
            "trips": [
                {
                    "id": trip_id,
                    "user_id": USER_ID,
                    "title": "Delhi to Manali Trip",
                    "destination": "Manali",
                    "status": "draft",
                    "currency": "INR",
                    "travellers": 2,
                    "context": {
                        "origin": "Delhi",
                        "destination": "Manali",
                        "travellers": {"adults": 2, "children": 0},
                    },
                }
            ],
            "conversations": [
                {"id": conv_id, "user_id": USER_ID, "trip_id": trip_id, "created_at": now}
            ],
            "messages": [
                {
                    "id": str(uuid4()),
                    "conversation_id": conv_id,
                    "role": "user",
                    "content": "Plan a trip to Manali from Delhi",
                    "tool_calls": None,
                    "created_at": now,
                },
                {
                    "id": str(uuid4()),
                    "conversation_id": conv_id,
                    "role": "assistant",
                    "content": "I have set your trip from Delhi to Manali.",
                    "tool_calls": None,
                    "created_at": now,
                },
            ],
            "trip_items": [],
            "bookings": [],
        }
        self.auth = FakeAuth()

    def table(self, name: str) -> FakeQuery:
        return FakeQuery(self.tables.setdefault(name, []))


def test_reopen_or_refresh_restores_full_trip_state() -> None:
    """Reproduces Phase 10 diagnosis: GET /api/trips/{id}/state is missing, so
    reopening a past conversation or refreshing loses messages, context, and trip sync."""
    trip_id = str(uuid4())
    conv_id = str(uuid4())
    fake_sb = FakeSupabase(trip_id, conv_id)
    app.dependency_overrides[get_supabase] = lambda: fake_sb
    client = TestClient(app)
    try:
        resp = client.get(
            f"/api/trips/{trip_id}/state",
            headers={"Authorization": "Bearer tok"},
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["conversation_id"] == conv_id
        assert len(body["messages"]) == 2
        assert body["context"]["origin"] == "Delhi"
        assert body["context"]["destination"] == "Manali"
        assert "items" in body
        assert "bookings" in body
    finally:
        app.dependency_overrides.clear()
