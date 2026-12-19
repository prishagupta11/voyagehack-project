from datetime import date, datetime, timedelta, timezone
import json
from types import SimpleNamespace
from uuid import uuid4

from fastapi.testclient import TestClient
import pytest

from app.agent import loop
from app.context import (
    TripContext,
    compute_missing_required,
    derive_trip_title,
    kolkata_today,
    merge_trip_context,
    resolve_relative_date,
)
from app.db import get_supabase
from app.main import app

USER_A = str(uuid4())
USER_B = str(uuid4())
TOKENS = {"tok-a": USER_A, "tok-b": USER_B}


class FakeQuery:
    def __init__(self, rows: list[dict]) -> None:
        self._rows = rows
        self._filters: list[tuple[str, str]] = []
        self._insert_row: dict | None = None
        self._update_fields: dict | None = None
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

    def update(self, fields: dict) -> "FakeQuery":
        self._update_fields = fields
        return self

    def execute(self) -> SimpleNamespace:
        if self._insert_row is not None:
            return SimpleNamespace(data=[self._insert_row])
        matched = [r for r in self._rows if all(str(r.get(c)) == str(v) for c, v in self._filters)]
        if self._update_fields is not None:
            for r in matched:
                r.update(self._update_fields)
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
            "trips": [],
            "trip_items": [],
            "bookings": [],
            "pending_actions": [],
            "trip_events": [],
            "trip_context_history": [],
            "conversations": [],
            "messages": [],
            "profiles": [],
        }
        self.auth = FakeAuth()

    def table(self, name: str) -> FakeQuery:
        return FakeQuery(self.tables.setdefault(name, []))


def _parse_sse(raw: str) -> list[tuple[str, dict]]:
    events: list[tuple[str, dict]] = []
    for block in raw.strip().split("\n\n"):
        lines = block.strip().splitlines()
        ev = lines[0].removeprefix("event: ").strip()
        data = json.loads(lines[1].removeprefix("data: ").strip())
        events.append((ev, data))
    return events


def test_tomorrow_resolves_to_kolkata_date() -> None:
    expected = kolkata_today() + timedelta(days=1)
    assert resolve_relative_date("tomorrow") == expected
    assert resolve_relative_date("tomorrow", today=date(2026, 12, 19)) == date(2026, 12, 20)


def test_inconsistent_date_patch_is_rejected() -> None:
    today = date(2026, 12, 19)
    ctx = TripContext()
    with pytest.raises(ValueError, match="end_date"):
        merge_trip_context(
            ctx,
            {"start_date": "2026-12-25", "end_date": "2026-12-22"},
            today=today,
        )
    with pytest.raises(ValueError, match="past"):
        merge_trip_context(ctx, {"start_date": "2026-12-10"}, today=today)
    assert ctx.version == 0


def test_title_generation_cases() -> None:
    assert derive_trip_title(TripContext(origin="Delhi", destination="Manali")) == "Delhi to Manali Trip"
    assert derive_trip_title(TripContext(destination="Manali")) == "Manali Trip"
    assert derive_trip_title(TripContext(origin="Delhi")) == "Trip from Delhi"
    assert derive_trip_title(TripContext()) == "New trip"


def test_scripted_conversation_preserves_context_and_changes_budget(monkeypatch) -> None:
    sb = FakeSupabase()
    trip_id = str(uuid4())
    sb.tables["trips"].append(
        {
            "id": trip_id,
            "user_id": USER_A,
            "title": "New trip",
            "destination": "Undecided",
            "status": "draft",
            "currency": "INR",
            "travellers": 1,
            "context": {},
            "title_custom": False,
        }
    )

    class ScriptedLLM:
        def __init__(self) -> None:
            self.step = 0
            self.models = self

        def generate_content(self, **kwargs: object) -> SimpleNamespace:
            contents = kwargs["contents"]
            last = contents[-1]  # type: ignore[index]
            has_tool_resp = any(
                getattr(p, "function_response", None) is not None for p in last.get("parts", [])
            )
            if has_tool_resp:
                return SimpleNamespace(function_calls=[], text="Updated your trip.")

            self.step += 1
            if self.step == 1:
                return SimpleNamespace(
                    function_calls=[
                        SimpleNamespace(
                            name="update_trip_context",
                            args={
                                "patch": {
                                    "origin": "Delhi",
                                    "destination": "Manali",
                                    "start_date": "tomorrow",
                                    "duration_days": 3,
                                    "budget": {"level": "mid", "currency": "INR"},
                                }
                            },
                        )
                    ]
                )
            if self.step == 2:
                return SimpleNamespace(
                    function_calls=[
                        SimpleNamespace(
                            name="update_trip_context",
                            args={"patch": {"budget": {"level": "budget"}}},
                        )
                    ]
                )
            return SimpleNamespace(
                function_calls=[
                    SimpleNamespace(
                        name="search_hotels",
                        args={"destination": "Manali"},
                    )
                ]
            )

    llm = ScriptedLLM()
    monkeypatch.setattr(loop, "_default_llm_client", lambda: llm)
    app.dependency_overrides[get_supabase] = lambda: sb
    try:
        client = TestClient(app)
        headers = {"Authorization": "Bearer tok-a"}

        r1 = client.post("/api/chat", headers=headers, json={"trip_id": trip_id, "message": "Plan a trip to Manali from Delhi"})
        assert r1.status_code == 200
        ev1 = _parse_sse(r1.text)
        conv_id = next(d["conversation_id"] for t, d in ev1 if t == "done")
        ctx1 = next(d["context"] for t, d in ev1 if t == "context_update")
        assert ctx1["origin"] == "Delhi"
        assert ctx1["destination"] == "Manali"
        assert ctx1["start_date"] == (kolkata_today() + timedelta(days=1)).isoformat()
        assert sb.tables["trips"][0]["title"] == "Delhi to Manali Trip"

        r2 = client.post("/api/chat", headers=headers, json={"conversation_id": conv_id, "trip_id": trip_id, "message": "Make it cheaper"})
        assert r2.status_code == 200
        ev2 = _parse_sse(r2.text)
        ctx2 = next(d["context"] for t, d in ev2 if t == "context_update")
        assert ctx2["origin"] == "Delhi"
        assert ctx2["destination"] == "Manali"
        assert ctx2["start_date"] == ctx1["start_date"]
        assert ctx2["budget"]["level"] == "budget"

        r3 = client.post("/api/chat", headers=headers, json={"conversation_id": conv_id, "trip_id": trip_id, "message": "Now find hotels"})
        assert r3.status_code == 200

        state = client.get(f"/api/trips/{trip_id}/state", headers=headers).json()
        assert state["context"]["origin"] == "Delhi"
        assert state["context"]["destination"] == "Manali"
        assert state["context"]["start_date"] == ctx1["start_date"]
        assert state["context"]["budget"]["level"] == "budget"
        assert len(state["messages"]) == 6
        assert len(sb.tables["trip_context_history"]) >= 2
    finally:
        app.dependency_overrides.clear()


def test_user_isolation_and_custom_title_preserved() -> None:
    sb = FakeSupabase()
    trip_id = str(uuid4())
    sb.tables["trips"].append(
        {
            "id": trip_id,
            "user_id": USER_A,
            "title": "New trip",
            "destination": "Undecided",
            "status": "draft",
            "currency": "INR",
            "travellers": 1,
            "context": {},
            "title_custom": False,
        }
    )
    app.dependency_overrides[get_supabase] = lambda: sb
    try:
        client = TestClient(app)
        headers_a = {"Authorization": "Bearer tok-a"}
        headers_b = {"Authorization": "Bearer tok-b"}

        # User B cannot read or patch User A's trip state
        assert client.get(f"/api/trips/{trip_id}/state", headers=headers_b).status_code == 404
        assert client.patch(f"/api/trips/{trip_id}", headers=headers_b, json={"title": "Hacked"}).status_code == 404

        # User A renames trip, then updates destination — custom title is preserved
        renamed = client.patch(f"/api/trips/{trip_id}", headers=headers_a, json={"title": "Winter Escape"})
        assert renamed.status_code == 200
        assert renamed.json()["title"] == "Winter Escape"
        assert renamed.json()["title_custom"] is True

        patched = client.patch(
            f"/api/trips/{trip_id}",
            headers=headers_a,
            json={"context_patch": {"origin": "Delhi", "destination": "Manali"}},
        )
        assert patched.status_code == 200
        assert patched.json()["title"] == "Winter Escape"

        missing = compute_missing_required(TripContext(origin="Delhi", destination="Manali"))
        assert "start date or duration" in missing
        assert "budget" in missing
    finally:
        app.dependency_overrides.clear()
