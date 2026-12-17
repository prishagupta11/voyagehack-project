from types import SimpleNamespace
from uuid import uuid4

from fastapi.testclient import TestClient

from app.db import get_supabase
from app.main import app

USER_A = str(uuid4())
USER_B = str(uuid4())
TOKENS = {"token-a": USER_A, "token-b": USER_B}


class FakeQuery:
    def __init__(self, rows: list[dict]) -> None:
        self._rows = rows
        self._filters: list[tuple[str, str]] = []
        self._insert_row: dict | None = None
        self._single = False

    def select(self, *_args: object) -> "FakeQuery":
        return self

    def eq(self, col: str, val: str) -> "FakeQuery":
        self._filters.append((col, val))
        return self

    def order(self, *_args: object, **_kwargs: object) -> "FakeQuery":
        return self

    def maybe_single(self) -> "FakeQuery":
        self._single = True
        return self

    def insert(self, payload: dict) -> "FakeQuery":
        row = {**payload, "id": str(uuid4())}
        self._rows.append(row)
        self._insert_row = row
        return self

    def execute(self) -> SimpleNamespace:
        if self._insert_row is not None:
            return SimpleNamespace(data=[self._insert_row])
        matched = [
            r for r in self._rows if all(str(r.get(c)) == str(v) for c, v in self._filters)
        ]
        if self._single:
            return SimpleNamespace(data=matched[0] if matched else None)
        return SimpleNamespace(data=matched)


class FakeAuth:
    def get_user(self, token: str) -> SimpleNamespace | None:
        uid = TOKENS.get(token)
        return SimpleNamespace(user=SimpleNamespace(id=uid)) if uid else None


class FakeSupabase:
    def __init__(self) -> None:
        self.tables: dict[str, list[dict]] = {"trips": [], "trip_items": []}
        self.auth = FakeAuth()

    def table(self, name: str) -> FakeQuery:
        return FakeQuery(self.tables.setdefault(name, []))


def _make_client() -> TestClient:
    fake_sb = FakeSupabase()
    app.dependency_overrides[get_supabase] = lambda: fake_sb
    return TestClient(app)


def test_unauthenticated_requests_return_401() -> None:
    app.dependency_overrides.clear()
    raw_client = TestClient(app)
    assert raw_client.get("/api/trips").status_code == 401

    client = _make_client()
    try:
        assert client.get("/api/trips").status_code == 401
        assert client.post("/api/trips", json={"title": "T", "destination": "D"}).status_code == 401
        assert client.get(f"/api/trips/{uuid4()}").status_code == 401
    finally:
        app.dependency_overrides.clear()


def test_trip_create_fetch_roundtrip_and_user_isolation() -> None:
    client = _make_client()
    try:
        headers_a = {"Authorization": "Bearer token-a"}
        headers_b = {"Authorization": "Bearer token-b"}

        created = client.post(
            "/api/trips",
            headers=headers_a,
            json={"title": "Tokyo Week", "destination": "Tokyo", "travellers": 2},
        )
        assert created.status_code == 201
        trip = created.json()
        assert trip["title"] == "Tokyo Week"
        assert trip["user_id"] == USER_A

        item_res = client.post(
            f"/api/trips/{trip['id']}/items",
            headers=headers_a,
            json={"type": "hotel", "day_index": 0, "order_index": 0, "source": "simulated"},
        )
        assert item_res.status_code == 201

        fetched = client.get(f"/api/trips/{trip['id']}", headers=headers_a)
        assert fetched.status_code == 200
        assert fetched.json()["id"] == trip["id"]
        assert len(fetched.json()["items"]) == 1

        # Second user cannot list or read first user's trip
        assert client.get("/api/trips", headers=headers_b).json() == []
        assert client.get(f"/api/trips/{trip['id']}", headers=headers_b).status_code == 404
        assert client.get(f"/api/trips/{trip['id']}/items", headers=headers_b).status_code == 404
    finally:
        app.dependency_overrides.clear()
