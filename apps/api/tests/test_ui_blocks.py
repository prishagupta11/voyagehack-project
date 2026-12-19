from datetime import datetime, timezone
import json
from types import SimpleNamespace
from uuid import uuid4

from fastapi.testclient import TestClient

from app.agent import loop
from app.agent.ui_blocks import build_ui_blocks
from app.config import settings
from app.db import get_supabase
from app.main import app


def test_build_ui_blocks_normalizes_options_itinerary_and_summary() -> None:
    opts = build_ui_blocks(
        "search_flights",
        {
            "offers": [
                {
                    "id": "flt-1",
                    "category": "flight",
                    "title": "IndiGo 6E-2041",
                    "price": "5400.00",
                    "currency": "INR",
                    "details": {"airline": "IndiGo", "duration_min": 155, "stops": 0},
                    "source": "simulated",
                }
            ]
        },
    )
    assert opts[0]["type"] == "options"
    assert opts[0]["items"][0]["duration_minutes"] == 155
    assert opts[0]["items"][0]["stops"] == 0

    itin = build_ui_blocks("build_itinerary", {"items": [{"id": "1", "day_index": 0}]})
    assert itin[0]["type"] == "itinerary_day"

    summary = build_ui_blocks("estimate_trip_cost", {"total_estimated": "12000", "currency": "INR"})
    assert summary[0]["type"] == "summary"


def test_chat_stream_emits_ui_blocks_sse(monkeypatch) -> None:
    uid = str(uuid4())
    tid = str(uuid4())
    now = datetime.now(timezone.utc).isoformat()
    tables: dict[str, list[dict]] = {
        "trips": [{"id": tid, "user_id": uid, "title": "Goa Trip", "destination": "Goa", "status": "draft", "currency": "INR", "travellers": 1, "context": {}, "title_custom": False}],
        "conversations": [],
        "messages": [],
        "profiles": [],
        "trip_items": [],
    }

    class Q:
        def __init__(self, rows: list[dict]) -> None:
            self._rows = rows
            self._filters: list[tuple[str, str]] = []
            self._insert: dict | None = None
            self._single = False

        def select(self, *_a: object) -> "Q": return self
        def eq(self, c: str, v: str) -> "Q":
            self._filters.append((c, v))
            return self
        def order(self, *_a: object, **_kw: object) -> "Q": return self
        def range(self, *_a: object) -> "Q": return self
        def maybe_single(self) -> "Q":
            self._single = True
            return self
        def insert(self, p: dict) -> "Q":
            row = {"created_at": now, **p, "id": p.get("id") or str(uuid4())}
            self._rows.append(row)
            self._insert = row
            return self
        def execute(self) -> SimpleNamespace:
            if self._insert is not None:
                return SimpleNamespace(data=[self._insert])
            m = [r for r in self._rows if all(str(r.get(c)) == str(v) for c, v in self._filters)]
            return SimpleNamespace(data=m[0] if (self._single and m) else (None if self._single else m))

    sb = SimpleNamespace(
        auth=SimpleNamespace(get_user=lambda t: SimpleNamespace(user=SimpleNamespace(id=uid)) if t == "tok" else None),
        table=lambda name: Q(tables.setdefault(name, [])),
    )

    class LLM:
        def __init__(self) -> None:
            self.models = self
        def generate_content(self, **kwargs: object) -> SimpleNamespace:
            last = kwargs["contents"][-1]  # type: ignore[index]
            if any(getattr(p, "function_response", None) is not None for p in last.get("parts", [])):
                return SimpleNamespace(function_calls=[], text="Here are your Goa stay options.")
            return SimpleNamespace(
                function_calls=[
                    SimpleNamespace(
                        name="search_hotels",
                        args={"destination": "Goa", "check_in": "2026-12-20", "check_out": "2026-12-22"},
                    )
                ]
            )

    monkeypatch.setattr(settings, "demo_mode", True)
    monkeypatch.setattr(loop, "_default_llm_client", lambda: LLM())
    app.dependency_overrides[get_supabase] = lambda: sb
    try:
        res = TestClient(app).post("/api/chat", headers={"Authorization": "Bearer tok"}, json={"trip_id": tid, "message": "Find hotels in Goa"})
        assert res.status_code == 200
        events = [
            (b.splitlines()[0].removeprefix("event: ").strip(), json.loads(b.splitlines()[1].removeprefix("data: ").strip()))
            for b in res.text.strip().split("\n\n")
        ]
        ui_evs = [d for t, d in events if t == "ui_blocks"]
        assert len(ui_evs) == 1
        assert ui_evs[0]["blocks"][0]["type"] == "options"
        assert len(ui_evs[0]["blocks"][0]["items"]) > 0
    finally:
        app.dependency_overrides.clear()
