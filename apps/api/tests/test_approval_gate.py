from datetime import datetime, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4

from fastapi.testclient import TestClient

from app.agent import loop
from app.db import get_supabase
from app.main import app
from app.tools.mock_provider import MockProvider
from app.tools.registry import get_default_provider
from app.tools.travel_provider import QuoteResult

USER_ID = str(uuid4())


class FakeQuery:
    def __init__(self, rows: list[dict]) -> None:
        self._rows = rows
        self._filters: list[tuple[str, str]] = []
        self._insert_row: dict | None = None
        self._update_data: dict | None = None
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

    def insert(self, payload: dict) -> "FakeQuery":
        row = {
            "created_at": datetime.now(timezone.utc).isoformat(),
            **payload,
            "id": payload.get("id") or str(uuid4()),
        }
        self._rows.append(row)
        self._insert_row = row
        return self

    def upsert(self, payload: dict) -> "FakeQuery":
        return self.insert(payload)

    def update(self, payload: dict) -> "FakeQuery":
        self._update_data = payload
        return self

    def execute(self) -> SimpleNamespace:
        if self._insert_row is not None:
            return SimpleNamespace(data=[self._insert_row])
        matched = [r for r in self._rows if all(str(r.get(c)) == str(v) for c, v in self._filters)]
        if self._update_data is not None:
            for r in matched:
                r.update(self._update_data)
            return SimpleNamespace(data=matched)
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
    def __init__(self) -> None:
        self.tables: dict[str, list[dict]] = {
            "trips": [{"id": str(uuid4()), "user_id": USER_ID, "title": "Goa", "destination": "Goa"}],
            "trip_items": [],
            "bookings": [],
            "pending_actions": [],
            "trip_events": [],
            "conversations": [],
            "messages": [],
            "profiles": [],
        }
        self.auth = FakeAuth()

    def table(self, name: str) -> FakeQuery:
        return FakeQuery(self.tables.setdefault(name, []))


class ScriptedGemini:
    def __init__(self, responses: list[SimpleNamespace]) -> None:
        self._responses = list(responses)
        self.models = self

    def generate_content(self, **_kwargs: object) -> SimpleNamespace:
        return self._responses.pop(0)


def test_booking_never_writes_row_until_approve_and_double_approve_is_idempotent(
    monkeypatch,
) -> None:
    sb = FakeSupabase()
    trip_id = sb.tables["trips"][0]["id"]
    provider = MockProvider()
    monkeypatch.setattr(loop, "get_default_provider", lambda: provider)
    monkeypatch.setattr(
        "app.routes.actions.get_default_provider",
        lambda: provider,
    )

    fake_llm = ScriptedGemini(
        [
            SimpleNamespace(
                function_calls=[
                    SimpleNamespace(
                        name="book_trip",
                        args={
                            "trip_id": trip_id,
                            "offer_id": "flt-del-goa-1",
                            "traveller_name": "Asha Rao",
                            "traveller_email": "asha@example.com",
                        },
                    )
                ]
            ),
            SimpleNamespace(function_calls=[], text="Please approve the booking in the UI."),
        ]
    )
    monkeypatch.setattr(loop, "_default_llm_client", lambda: fake_llm)
    app.dependency_overrides[get_supabase] = lambda: sb
    try:
        client = TestClient(app)
        res = client.post(
            "/api/chat",
            headers={"Authorization": "Bearer tok"},
            json={"trip_id": trip_id, "message": "Book the IndiGo flight"},
        )
        assert res.status_code == 200
        assert len(sb.tables["pending_actions"]) == 1
        assert len(sb.tables["bookings"]) == 0  # never booked before approve!

        action_id = sb.tables["pending_actions"][0]["id"]
        first = client.post(f"/api/actions/{action_id}/approve", headers={"Authorization": "Bearer tok"})
        assert first.status_code == 200
        assert first.json()["idempotent"] is False
        assert len(sb.tables["bookings"]) == 1

        second = client.post(f"/api/actions/{action_id}/approve", headers={"Authorization": "Bearer tok"})
        assert second.status_code == 200
        assert second.json()["idempotent"] is True
        assert len(sb.tables["bookings"]) == 1  # executed only once
    finally:
        app.dependency_overrides.clear()


def test_expired_action_is_rejected() -> None:
    sb = FakeSupabase()
    trip_id = sb.tables["trips"][0]["id"]
    action_id = str(uuid4())
    sb.tables["pending_actions"].append(
        {
            "id": action_id,
            "trip_id": trip_id,
            "kind": "book_trip",
            "summary": "Book flight",
            "payload": {
                "trip_id": trip_id,
                "offer_id": "flt-del-goa-1",
                "traveller_name": "Asha",
                "traveller_email": "asha@example.com",
                "quoted_price": "5400.00",
            },
            "status": "pending",
            "expires_at": (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat(),
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
    )
    app.dependency_overrides[get_supabase] = lambda: sb
    try:
        client = TestClient(app)
        res = client.post(f"/api/actions/{action_id}/approve", headers={"Authorization": "Bearer tok"})
        assert res.status_code == 409
        assert "expired" in res.json()["detail"].lower()
        assert len(sb.tables["bookings"]) == 0
    finally:
        app.dependency_overrides.clear()


def test_price_change_at_approval_blocks_execution(monkeypatch) -> None:
    sb = FakeSupabase()
    trip_id = sb.tables["trips"][0]["id"]
    action_id = str(uuid4())
    sb.tables["pending_actions"].append(
        {
            "id": action_id,
            "trip_id": trip_id,
            "kind": "book_trip",
            "summary": "Book flight",
            "payload": {
                "trip_id": trip_id,
                "offer_id": "flt-del-goa-1",
                "traveller_name": "Asha",
                "traveller_email": "asha@example.com",
                "quoted_price": "5400.00",
            },
            "status": "pending",
            "expires_at": (datetime.now(timezone.utc) + timedelta(minutes=20)).isoformat(),
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
    )
    provider = get_default_provider()
    monkeypatch.setattr(
        provider,
        "get_quote",
        lambda offer_id: QuoteResult(
            offer_id=offer_id,
            available=True,
            price=Decimal("7500.00"),
            currency="INR",
            price_changed=True,
        ),
    )
    app.dependency_overrides[get_supabase] = lambda: sb
    try:
        client = TestClient(app)
        res = client.post(f"/api/actions/{action_id}/approve", headers={"Authorization": "Bearer tok"})
        assert res.status_code == 409
        assert "price changed" in res.json()["detail"].lower()
        assert len(sb.tables["bookings"]) == 0
    finally:
        app.dependency_overrides.clear()
