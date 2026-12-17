from datetime import datetime, timezone
from decimal import Decimal
from types import SimpleNamespace
from uuid import UUID, uuid4

from fastapi.testclient import TestClient

from app.agent import loop
from app.db import get_supabase
from app.main import app
from app.tools.bookings_read import answer_booking_question
from app.tools.mock_provider import MockProvider

USER_A = str(uuid4())
USER_B = str(uuid4())
TOKENS = {"tok-a": USER_A, "tok-b": USER_B}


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
        uid = TOKENS.get(token)
        return SimpleNamespace(user=SimpleNamespace(id=uid)) if uid else None


class FakeSupabase:
    def __init__(self) -> None:
        self.tables: dict[str, list[dict]] = {
            "trips": [
                {
                    "id": str(uuid4()),
                    "user_id": USER_A,
                    "title": "Goa Getaway",
                    "destination": "Goa",
                    "budget_total": "30000.00",
                    "currency": "INR",
                    "status": "planned",
                    "travellers": 2,
                }
            ],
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


def test_partial_booking_failure_rolls_back_and_leaves_no_confirmed_bookings(monkeypatch) -> None:
    sb = FakeSupabase()
    trip_id = sb.tables["trips"][0]["id"]
    provider = MockProvider()
    monkeypatch.setattr(loop, "get_default_provider", lambda: provider)
    monkeypatch.setattr("app.routes.actions.get_default_provider", lambda: provider)

    class FakeLLM:
        def __init__(self) -> None:
            self.turn = 0
            self.models = self

        def generate_content(self, **_kw: object) -> SimpleNamespace:
            self.turn += 1
            if self.turn == 1:
                return SimpleNamespace(
                    function_calls=[
                        SimpleNamespace(
                            name="book_trip",
                            args={
                                "trip_id": trip_id,
                                "items": [
                                    {"offer_id": "flt-del-goa-1"},
                                    {"offer_id": "htl-goa-1"},
                                ],
                                "traveller_name": "Asha Rao",
                                "traveller_email": "asha@example.com",
                            },
                        )
                    ]
                )
            return SimpleNamespace(function_calls=[], text="Approve to book.")

    monkeypatch.setattr(loop, "_default_llm_client", lambda: FakeLLM())
    app.dependency_overrides[get_supabase] = lambda: sb
    try:
        client = TestClient(app)
        res = client.post(
            "/api/chat",
            headers={"Authorization": "Bearer tok-a"},
            json={"trip_id": trip_id, "message": "Book both"},
        )
        assert res.status_code == 200
        assert len(sb.tables["bookings"]) == 0  # nothing booked before approval

        # Make the second item fail during book() while first succeeds
        orig_book = provider.book

        def flaky_book(offer_id: str, traveller: object) -> object:
            if offer_id == "htl-goa-1":
                raise RuntimeError("Simulated provider timeout on hotel")
            return orig_book(offer_id, traveller)  # type: ignore[arg-type]

        monkeypatch.setattr(provider, "book", flaky_book)
        action_id = sb.tables["pending_actions"][0]["id"]
        approve_res = client.post(
            f"/api/actions/{action_id}/approve",
            headers={"Authorization": "Bearer tok-a"},
        )
        assert approve_res.status_code == 409
        assert "rolled back" in approve_res.json()["detail"].lower()

        confirmed = [b for b in sb.tables["bookings"] if b["status"] == "confirmed"]
        assert len(confirmed) == 0
        # Provider booking for first item was also cancelled
        assert all(b.status == "cancelled" for b in provider._bookings.values())  # noqa: SLF001
    finally:
        app.dependency_overrides.clear()


def test_dashboard_totals_qa_and_voucher_security(monkeypatch) -> None:
    sb = FakeSupabase()
    trip_id = sb.tables["trips"][0]["id"]
    provider = MockProvider()
    monkeypatch.setattr("app.routes.actions.get_default_provider", lambda: provider)

    # Create a pending action and approve it cleanly
    app.dependency_overrides[get_supabase] = lambda: sb
    try:
        from app.agent.approval import propose_action

        action, _ = propose_action(
            sb,  # type: ignore[arg-type]
            UUID(USER_A),
            "book_trip",
            {
                "trip_id": trip_id,
                "items": [{"offer_id": "flt-del-goa-1"}, {"offer_id": "htl-goa-1"}],
                "traveller_name": "Asha Rao",
                "traveller_email": "asha@example.com",
            },
            provider,
        )
        client = TestClient(app)
        approve_res = client.post(
            f"/api/actions/{action.id}/approve",
            headers={"Authorization": "Bearer tok-a"},
        )
        assert approve_res.status_code == 200

        dash = client.get(f"/api/trips/{trip_id}/dashboard", headers={"Authorization": "Bearer tok-a"})
        assert dash.status_code == 200
        body = dash.json()
        booking_sum = sum(Decimal(b["price"]) for b in body["bookings"] if b["status"] != "cancelled")
        assert Decimal(body["budget"]["booked"]) == booking_sum

        booking_id = body["bookings"][0]["id"]
        unknown_qa = answer_booking_question(
            booking_id, "Does this include scuba gear?", sb=sb, user_id=UUID(USER_A)  # type: ignore[arg-type]
        )
        assert "not in your booking details" in unknown_qa["answer"].lower()

        known_qa = answer_booking_question(
            booking_id, "What is the cancellation policy?", sb=sb, user_id=UUID(USER_A)  # type: ignore[arg-type]
        )
        assert "free cancellation" in known_qa["answer"].lower()

        voucher = client.get(
            f"/api/bookings/{booking_id}/voucher", headers={"Authorization": "Bearer tok-a"}
        )
        assert voucher.status_code == 200
        assert "SIMULATED" in voucher.text
        assert body["bookings"][0]["provider_ref"] in voucher.text

        # Second user cannot fetch first user's voucher
        other_voucher = client.get(
            f"/api/bookings/{booking_id}/voucher", headers={"Authorization": "Bearer tok-b"}
        )
        assert other_voucher.status_code == 404
    finally:
        app.dependency_overrides.clear()
