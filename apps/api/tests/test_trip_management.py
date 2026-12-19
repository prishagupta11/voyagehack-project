from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from uuid import uuid4

from fastapi.testclient import TestClient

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
        self._delete = False
        self._single = False

    def select(self, *_a: object) -> "FakeQuery": return self
    def eq(self, c: str, v: str) -> "FakeQuery":
        self._filters.append((c, v))
        return self
    def order(self, *_a: object, **_kw: object) -> "FakeQuery": return self
    def maybe_single(self) -> "FakeQuery":
        self._single = True
        return self
    def insert(self, p: dict) -> "FakeQuery":
        row = {"created_at": datetime.now(timezone.utc).isoformat(), **p, "id": p.get("id") or str(uuid4())}
        self._rows.append(row)
        self._insert_row = row
        return self
    def update(self, f: dict) -> "FakeQuery":
        self._update_fields = f
        return self
    def delete(self) -> "FakeQuery":
        self._delete = True
        return self
    def execute(self) -> SimpleNamespace:
        if self._insert_row is not None:
            return SimpleNamespace(data=[self._insert_row])
        matched = [r for r in self._rows if all(str(r.get(c)) == str(v) for c, v in self._filters)]
        if self._delete:
            for r in matched:
                self._rows.remove(r)
            return SimpleNamespace(data=matched)
        if self._update_fields is not None:
            for r in matched:
                r.update(self._update_fields)
            return SimpleNamespace(data=matched)
        return SimpleNamespace(data=matched[0] if (self._single and matched) else (None if self._single else matched))


def _make_sb() -> SimpleNamespace:
    tid = str(uuid4())
    i1 = str(uuid4())
    i2 = str(uuid4())
    tables: dict[str, list[dict]] = {
        "trips": [{"id": tid, "user_id": USER_A, "title": "Goa Trip", "destination": "Goa", "status": "planned", "currency": "INR", "travellers": 2, "budget_total": "20000.00", "context": {}, "title_custom": False}],
        "trip_items": [
            {"id": i1, "trip_id": tid, "type": "activity", "day_index": 0, "order_index": 0, "start_time": "2026-12-20T09:00:00Z", "end_time": "2026-12-20T11:00:00Z", "lat": 15.49, "lng": 73.82, "currency": "INR", "source": "simulated", "details": {"title": "Fort Aguada"}, "status": "proposed"},
            {"id": i2, "trip_id": tid, "type": "activity", "day_index": 0, "order_index": 1, "start_time": "2026-12-20T10:30:00Z", "end_time": "2026-12-20T12:00:00Z", "lat": 15.55, "lng": 73.75, "currency": "INR", "source": "simulated", "details": {"title": "Baga Beach"}, "status": "proposed"},
        ],
        "bookings": [],
        "expenses": [],
        "trip_shortlist": [],
        "pending_actions": [],
        "trip_events": [],
    }
    return SimpleNamespace(
        auth=SimpleNamespace(get_user=lambda t: SimpleNamespace(user=SimpleNamespace(id=TOKENS[t])) if t in TOKENS else None),
        table=lambda name: FakeQuery(tables.setdefault(name, [])),
        tables=tables,
        tid=tid,
        i1=i1,
        i2=i2,
    )


def test_reorder_updates_legs_warns_overlap_and_enforces_user_isolation() -> None:
    sb = _make_sb()
    app.dependency_overrides[get_supabase] = lambda: sb
    try:
        client = TestClient(app)
        ha = {"Authorization": "Bearer tok-a"}
        hb = {"Authorization": "Bearer tok-b"}

        # User B cannot edit A's itinerary, shortlist, or expenses
        assert client.patch(f"/api/trips/{sb.tid}/items/{sb.i1}", headers=hb, json={"order_index": 1}).status_code == 404
        assert client.post(f"/api/trips/{sb.tid}/shortlist", headers=hb, json={"kind": "hotels", "snapshot": {}}).status_code == 404
        assert client.post(f"/api/trips/{sb.tid}/expenses", headers=hb, json={"category": "food", "amount": 500}).status_code == 404

        # User A edits stop -> recomputes travel legs and detects overlap warning (10:30 < 11:00)
        r = client.patch(f"/api/trips/{sb.tid}/items/{sb.i2}", headers=ha, json={"day_index": 0, "order_index": 1})
        assert r.status_code == 200
        body = r.json()
        assert len(body["warnings"]) == 1
        assert "overlaps" in body["warnings"][0]
        assert body["items"][1]["details"]["travel_minutes_from_prev"] >= 0
    finally:
        app.dependency_overrides.clear()


def test_replan_creates_diff_without_mutating_before_approval() -> None:
    sb = _make_sb()
    app.dependency_overrides[get_supabase] = lambda: sb
    try:
        client = TestClient(app)
        ha = {"Authorization": "Bearer tok-a"}
        before_items = list(sb.tables["trip_items"])
        r = client.post(f"/api/trips/{sb.tid}/replan", headers=ha, json={"reason": "Dates changed"})
        assert r.status_code == 200
        assert r.json()["pending_action"]["status"] == "pending"
        assert sb.tables["trip_items"] == before_items
    finally:
        app.dependency_overrides.clear()


def test_expenses_external_bookings_rollup_shortlist_and_export() -> None:
    sb = _make_sb()
    app.dependency_overrides[get_supabase] = lambda: sb
    try:
        client = TestClient(app)
        ha = {"Authorization": "Bearer tok-a"}

        # Shortlist with stale snapshot
        stale_ts = (datetime.now(timezone.utc) - timedelta(minutes=10)).isoformat()
        s1 = client.post(f"/api/trips/{sb.tid}/shortlist", headers=ha, json={"kind": "hotels", "snapshot": {"title": "Hotel A", "source": "simulated", "fetched_at": stale_ts}})
        assert s1.status_code == 201
        refreshed = client.post(f"/api/trips/{sb.tid}/shortlist/{s1.json()['id']}/refresh", headers=ha)
        assert refreshed.status_code == 200
        assert refreshed.json()["snapshot"]["fetched_at"] != stale_ts

        # External booking + expense roll up into dashboard budget
        ext = client.post(
            f"/api/trips/{sb.tid}/bookings/external",
            headers=ha,
            json={"provider": "MakeMyTrip", "confirmation_number": "MMT999", "title": "Flight DEL-GOI", "price": 5500, "dates": "Dec 20"},
        )
        assert ext.status_code == 201
        assert ext.json()["status"] == "confirmed_by_user"

        exp = client.post(f"/api/trips/{sb.tid}/expenses", headers=ha, json={"category": "food", "amount": 1500, "kind": "spent", "note": "Dinner"})
        assert exp.status_code == 201

        dash = client.get(f"/api/trips/{sb.tid}/dashboard", headers=ha).json()
        assert dash["budget"]["booked"] == "7000.00"
        assert dash["budget"]["by_category"]["food"] == "1500.00"

        # Printable HTML export
        html_res = client.get(f"/api/trips/{sb.tid}/export", headers=ha)
        assert html_res.status_code == 200
        assert "Recorded by you" in html_res.text
        assert "fetched_at:" in html_res.text
        assert "Simulated" in html_res.text
    finally:
        app.dependency_overrides.clear()
