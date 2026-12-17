from datetime import datetime, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace
from uuid import UUID, uuid4

from fastapi.testclient import TestClient

from app.agent import loop
from app.agent.approval import propose_action
from app.config import settings
from app.db import get_supabase
from app.main import app
from app.tools import maps
from app.tools.mock_provider import MockProvider

USER_ID = str(uuid4())


class FakeQuery:
    def __init__(self, rows: list[dict]) -> None:
        self._rows = rows
        self._filters: list[tuple[str, str]] = []
        self._insert_row: dict | None = None
        self._update_data: dict | None = None
        self._delete_mode = False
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

    def delete(self) -> "FakeQuery":
        self._delete_mode = True
        return self

    def execute(self) -> SimpleNamespace:
        if self._insert_row is not None:
            return SimpleNamespace(data=[self._insert_row])
        matched = [r for r in self._rows if all(str(r.get(c)) == str(v) for c, v in self._filters)]
        if self._delete_mode:
            for r in matched:
                self._rows.remove(r)
            return SimpleNamespace(data=matched)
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
        trip_id = str(uuid4())
        self.tables: dict[str, list[dict]] = {
            "trips": [
                {
                    "id": trip_id,
                    "user_id": USER_ID,
                    "title": "Goa Trip",
                    "destination": "Goa",
                    "start_date": "2027-04-01",
                    "end_date": "2027-04-03",
                    "travellers": 2,
                    "currency": "INR",
                    "status": "planned",
                }
            ],
            "trip_items": [
                {
                    "id": str(uuid4()),
                    "trip_id": trip_id,
                    "type": "hotel",
                    "day_index": 0,
                    "order_index": 0,
                    "start_time": "2027-04-01T14:00:00+00:00",
                    "end_time": "2027-04-03T11:00:00+00:00",
                    "cost": "14500.00",
                    "currency": "INR",
                    "source": "simulated",
                    "details": {"title": "Taj Fort Aguada", "offer_id": "htl-goa-1"},
                    "status": "confirmed",
                },
                {
                    "id": str(uuid4()),
                    "trip_id": trip_id,
                    "type": "transfer",
                    "day_index": 0,
                    "order_index": 1,
                    "start_time": "2027-04-01T10:00:00+00:00",
                    "end_time": "2027-04-01T10:45:00+00:00",
                    "cost": "1600.00",
                    "currency": "INR",
                    "source": "simulated",
                    "details": {"title": "Airport Transfer"},
                    "status": "confirmed",
                },
                {
                    "id": str(uuid4()),
                    "trip_id": trip_id,
                    "type": "activity",
                    "day_index": 1,
                    "order_index": 0,
                    "start_time": "2027-04-02T10:00:00+00:00",
                    "end_time": "2027-04-02T12:00:00+00:00",
                    "cost": "2200.00",
                    "currency": "INR",
                    "source": "simulated",
                    "details": {"title": "Old Goa Tour"},
                    "status": "proposed",
                },
            ],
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


def test_shift_dates_cascade_and_approval(monkeypatch) -> None:
    maps._CACHE.clear()
    monkeypatch.setattr(settings, "google_maps_api_key", "")
    sb = FakeSupabase()
    trip_id = sb.tables["trips"][0]["id"]
    provider = MockProvider()
    monkeypatch.setattr("app.routes.actions.get_default_provider", lambda: provider)

    action, _ = propose_action(
        sb,  # type: ignore[arg-type]
        UUID(USER_ID),
        "propose_modification",
        {"trip_id": trip_id, "change": {"kind": "shift_dates", "days_delta": 2}},
        provider,
    )
    assert sb.tables["trips"][0]["start_date"] == "2027-04-01"

    app.dependency_overrides[get_supabase] = lambda: sb
    try:
        client = TestClient(app)
        res = client.post(f"/api/actions/{action.id}/approve", headers={"Authorization": "Bearer tok"})
        assert res.status_code == 200
        assert sb.tables["trips"][0]["start_date"] == "2027-04-03"
        assert sb.tables["trips"][0]["end_date"] == "2027-04-05"
        hotel = next(i for i in sb.tables["trip_items"] if i["type"] == "hotel")
        transfer = next(i for i in sb.tables["trip_items"] if i["type"] == "transfer")
        assert hotel["start_time"].startswith("2027-04-03")
        assert transfer["start_time"].startswith("2027-04-03")
        assert any(e["kind"] == "propose_modification_approved" for e in sb.tables["trip_events"])
    finally:
        app.dependency_overrides.clear()
        maps._CACHE.clear()


def test_cancellation_rebooking_and_disruption_flow(monkeypatch) -> None:
    sb = FakeSupabase()
    trip_id = sb.tables["trips"][0]["id"]
    provider = MockProvider()
    monkeypatch.setattr(loop, "get_default_provider", lambda: provider)
    monkeypatch.setattr("app.routes.actions.get_default_provider", lambda: provider)

    # Seed a confirmed flight booking
    pb = provider.book("flt-del-goa-1", {"name": "Asha", "email": "asha@example.com"})  # type: ignore[arg-type]
    booking_id = str(uuid4())
    sb.tables["bookings"].append(
        {
            "id": booking_id,
            "trip_id": trip_id,
            "item_id": None,
            "provider": "mock",
            "provider_ref": pb.provider_ref,
            "status": "confirmed",
            "price": str(pb.price),
            "currency": pb.currency,
            "voucher": {"traveller_name": "Asha", "traveller_email": "asha@example.com"},
            "policy": pb.policy.model_dump(mode="json"),
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
    )

    # 1) Propose cancellation shows exact refund and flags dependent items; executes only on approve
    cancel_action, _ = propose_action(
        sb, UUID(USER_ID), "propose_cancellation", {"booking_id": booking_id}, provider  # type: ignore[arg-type]
    )
    assert Decimal(cancel_action.payload["refund_amount"]) == Decimal("5400.00")
    assert len(cancel_action.payload["dependent_items"]) == 2
    assert sb.tables["bookings"][0]["status"] == "confirmed"

    # 2) Simulate flight cancellation produces a proposal within 1 agent turn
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
                            name="propose_rebooking",
                            args={"booking_id": booking_id, "reason": "flight_cancelled"},
                        )
                    ]
                )
            return SimpleNamespace(function_calls=[], text="Your flight was cancelled; approve rebooking.")

    monkeypatch.setattr(loop, "_default_llm_client", lambda: FakeLLM())
    app.dependency_overrides[get_supabase] = lambda: sb
    try:
        client = TestClient(app)
        dis_res = client.post(
            "/api/dev/simulate-disruption",
            headers={"Authorization": "Bearer tok"},
            json={"booking_id": booking_id, "kind": "flight_cancelled"},
        )
        assert dis_res.status_code == 200
        assert any(e["type"] == "proposal" for e in dis_res.json()["agent_events"])
        assert any(e["kind"] == "disruption_flight_cancelled" for e in sb.tables["trip_events"])

        # Rebooking never executes without approval
        assert sb.tables["bookings"][0]["status"] == "confirmed"
        rebook_action = next(a for a in sb.tables["pending_actions"] if a["kind"] == "propose_rebooking")

        # Approve rebooking
        app_res = client.post(
            f"/api/actions/{rebook_action['id']}/approve",
            headers={"Authorization": "Bearer tok"},
        )
        assert app_res.status_code == 200
        assert sb.tables["bookings"][0]["status"] == "cancelled"
        assert len(sb.tables["bookings"]) == 2
        assert sb.tables["bookings"][1]["status"] == "confirmed"
        assert any(e["kind"] == "propose_rebooking_approved" for e in sb.tables["trip_events"])

        # Double approve is idempotent
        dup = client.post(
            f"/api/actions/{rebook_action['id']}/approve",
            headers={"Authorization": "Bearer tok"},
        )
        assert dup.status_code == 200
        assert dup.json()["idempotent"] is True
        assert len(sb.tables["bookings"]) == 2
    finally:
        app.dependency_overrides.clear()
