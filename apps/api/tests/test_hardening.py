import json
import logging
from types import SimpleNamespace
from uuid import uuid4

from fastapi.testclient import TestClient

from app.config import settings
from app.db import get_supabase
from app.logging_utils import JsonFormatter, log_tool_call, request_id_var, trip_id_var
from app.main import app
from app.reliability import chat_rate_limiter, maps_breaker, maps_trip_cap
from app.tools import maps

USER_ID = str(uuid4())


class _DummyQuery:
    def __init__(self, rows: list[dict]) -> None:
        self._rows = rows
        self._filters: list[tuple[str, str]] = []
        self._insert_row: dict | None = None
        self._single = False

    def select(self, *_a: object) -> "_DummyQuery":
        return self

    def eq(self, col: str, val: str) -> "_DummyQuery":
        self._filters.append((col, val))
        return self

    def order(self, *_a: object, **_kw: object) -> "_DummyQuery":
        return self

    def range(self, *_a: object) -> "_DummyQuery":
        return self

    def maybe_single(self) -> "_DummyQuery":
        self._single = True
        return self

    def insert(self, payload: dict) -> "_DummyQuery":
        row = {**payload, "id": payload.get("id") or str(uuid4()), "created_at": "2027-01-01T00:00:00Z"}
        self._rows.append(row)
        self._insert_row = row
        return self

    def execute(self) -> SimpleNamespace:
        if self._insert_row is not None:
            return SimpleNamespace(data=[self._insert_row])
        matched = [r for r in self._rows if all(str(r.get(c)) == str(v) for c, v in self._filters)]
        if self._single:
            return SimpleNamespace(data=matched[0] if matched else None)
        return SimpleNamespace(data=matched)


class _DummyDB:
    def __init__(self) -> None:
        self.tables: dict[str, list[dict]] = {"conversations": [], "messages": [], "profiles": [], "trips": [], "trip_items": []}
        self.auth = SimpleNamespace(
            get_user=lambda t: SimpleNamespace(user=SimpleNamespace(id=USER_ID)) if t == "tok" else None
        )

    def table(self, name: str) -> _DummyQuery:
        return _DummyQuery(self.tables.setdefault(name, []))


def test_maps_breaker_and_trip_cap_fall_back_to_fixtures(monkeypatch) -> None:
    maps._CACHE.clear()
    maps_breaker.reset()
    maps_trip_cap.clear()
    monkeypatch.setattr(settings, "google_maps_api_key", "AIza-fake")
    monkeypatch.setattr(settings, "maps_trip_cap", 1)

    for _ in range(3):
        maps_breaker.record_failure()
    assert maps_breaker.is_open() is True
    out = maps.nearby_amenities(15.49, 73.82)
    assert out.source == "fixture"

    maps_breaker.reset()
    maps._CACHE.clear()
    tok = trip_id_var.set("trip-cap-test")
    try:
        assert maps_trip_cap.try_consume("trip-cap-test", 1) is True
        assert maps._use_fixtures() is True  # cap reached -> falls back to fixtures
    finally:
        trip_id_var.reset(tok)
        maps_trip_cap.clear()
        maps._CACHE.clear()


def test_chat_rate_limit_and_demo_mode(monkeypatch) -> None:
    chat_rate_limiter.clear()
    monkeypatch.setattr(settings, "demo_mode", True)
    monkeypatch.setattr(settings, "chat_rate_limit_per_min", 1)
    db = _DummyDB()
    app.dependency_overrides[get_supabase] = lambda: db
    try:
        client = TestClient(app)
        first = client.post(
            "/api/chat",
            headers={"Authorization": "Bearer tok"},
            json={"message": "Plan my Goa itinerary"},
        )
        assert first.status_code == 200
        assert "X-Request-Id" in first.headers
        assert "event: done" in first.text

        second = client.post(
            "/api/chat",
            headers={"Authorization": "Bearer tok"},
            json={"message": "Another message"},
        )
        assert second.status_code == 429
    finally:
        app.dependency_overrides.clear()
        chat_rate_limiter.clear()


def test_structured_json_logging_format(caplog) -> None:
    t1 = request_id_var.set("req-123")
    t2 = trip_id_var.set("trip-456")
    try:
        formatter = JsonFormatter()
        record = logging.LogRecord(
            name="travel_copilot",
            level=logging.INFO,
            pathname=__file__,
            lineno=1,
            msg="tool_call",
            args=(),
            exc_info=None,
        )
        record.tool = "search_hotels"
        record.duration_ms = 12.5
        record.ok = True
        parsed = json.loads(formatter.format(record))
        assert parsed["request_id"] == "req-123"
        assert parsed["trip_id"] == "trip-456"
        assert parsed["tool"] == "search_hotels"
        assert parsed["ok"] is True
        log_tool_call("search_hotels", 12.5, True)
    finally:
        request_id_var.reset(t1)
        trip_id_var.reset(t2)
