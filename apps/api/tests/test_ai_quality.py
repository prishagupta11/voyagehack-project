from datetime import datetime, timezone
from types import SimpleNamespace
from uuid import uuid4

from fastapi.testclient import TestClient

from app.agent import loop
from app.agent.loop import _LAST_OPTIONS, resolve_option_reference
from app.db import get_supabase
from app.main import app

USER_ID = str(uuid4())


class FakeQuery:
    def __init__(self, rows: list[dict]) -> None:
        self._rows = rows
        self._filters: list[tuple[str, str]] = []
        self._insert_row: dict | None = None
        self._update_fields: dict | None = None
        self._single = False
        self._desc = False
        self._limit: int | None = None

    def select(self, *_a: object) -> "FakeQuery": return self
    def eq(self, c: str, v: str) -> "FakeQuery":
        self._filters.append((c, v))
        return self
    def order(self, *_a: object, desc: bool = False, **_kw: object) -> "FakeQuery":
        self._desc = desc
        return self
    def range(self, s: int, e: int) -> "FakeQuery":
        self._limit = e - s + 1
        return self
    def maybe_single(self) -> "FakeQuery":
        self._single = True
        return self
    def insert(self, p: dict) -> "FakeQuery":
        row = {"created_at": datetime.now(timezone.utc).isoformat(), **p, "id": p.get("id") or str(uuid4())}
        self._rows.append(row)
        self._insert_row = row
        return self
    def upsert(self, p: dict) -> "FakeQuery":
        existing = [r for r in self._rows if str(r.get("user_id")) == str(p.get("user_id"))]
        if existing:
            existing[0].update(p)
            self._insert_row = existing[0]
            return self
        return self.insert(p)
    def update(self, f: dict) -> "FakeQuery":
        self._update_fields = f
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
        return SimpleNamespace(data=matched[0] if (self._single and matched) else (None if self._single else matched))


def _make_sb() -> SimpleNamespace:
    tables: dict[str, list[dict]] = {
        "trips": [],
        "conversations": [],
        "messages": [],
        "profiles": [],
        "trip_items": [],
        "trip_context_history": [],
    }
    return SimpleNamespace(
        auth=SimpleNamespace(get_user=lambda t: SimpleNamespace(user=SimpleNamespace(id=USER_ID)) if t == "tok" else None),
        table=lambda name: FakeQuery(tables.setdefault(name, [])),
        tables=tables,
    )


def test_ordinal_and_ambiguous_reference_resolution() -> None:
    opts = [
        {"id": "htl-1", "kind": "hotels", "title": "Hotel A", "price": "4000"},
        {"id": "htl-2", "kind": "hotels", "title": "Hotel B", "price": "6500"},
        {"id": "flt-1", "kind": "flights", "title": "Flight X", "price": "5200"},
    ]
    r1 = resolve_option_reference("the second one", opts)
    assert r1["ambiguous"] is False
    assert r1["resolved"]["id"] == "htl-2"

    r2 = resolve_option_reference("that hotel", opts)
    assert r2["ambiguous"] is True
    assert len(r2["candidates"]) == 2

    r3 = resolve_option_reference("the cheaper flight", opts)
    assert r3["ambiguous"] is False
    assert r3["resolved"]["id"] == "flt-1"


def test_focus_sent_with_chat_persists_in_context(monkeypatch) -> None:
    sb = _make_sb()
    tid = str(uuid4())
    sb.tables["trips"].append(
        {"id": tid, "user_id": USER_ID, "title": "Goa Trip", "destination": "Goa", "status": "draft", "currency": "INR", "travellers": 1, "context": {}, "title_custom": False}
    )

    class LLM:
        def __init__(self) -> None:
            self.models = self
        def generate_content(self, **_kw: object) -> SimpleNamespace:
            return SimpleNamespace(function_calls=[], text="Here are hotels near Baga Beach.")

    monkeypatch.setattr(loop, "_default_llm_client", lambda: LLM())
    app.dependency_overrides[get_supabase] = lambda: sb
    try:
        res = TestClient(app).post(
            "/api/chat",
            headers={"Authorization": "Bearer tok"},
            json={
                "trip_id": tid,
                "message": "Show me hotels near this location",
                "focus": {"type": "place", "id": "p-baga", "title": "Baga Beach", "lat": 15.55, "lng": 73.75},
            },
        )
        assert res.status_code == 200
        assert sb.tables["trips"][0]["context"]["focus"]["id"] == "p-baga"
    finally:
        app.dependency_overrides.clear()


def test_profile_preferences_allowlist_and_clear() -> None:
    sb = _make_sb()
    app.dependency_overrides[get_supabase] = lambda: sb
    try:
        client = TestClient(app)
        h = {"Authorization": "Bearer tok"}
        r1 = client.patch(
            "/api/profile/preferences",
            headers=h,
            json={"budget_level": "mid", "pace": "relaxed", "sensitive_field": "ignored"},
        )
        assert r1.status_code == 200
        assert r1.json() == {"budget_level": "mid", "pace": "relaxed"}

        r2 = client.patch("/api/profile/preferences", headers=h, json={"pace": None})
        assert r2.status_code == 200
        assert r2.json() == {"budget_level": "mid"}
    finally:
        app.dependency_overrides.clear()
