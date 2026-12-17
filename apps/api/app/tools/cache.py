import time
from typing import Any


class TTLCache:
    """Minimal in-memory TTL cache backed by a dict and monotonic clock."""

    def __init__(self, ttl_seconds: float = 300.0, max_entries: int = 512) -> None:
        self._ttl = ttl_seconds
        self._max_entries = max_entries
        self._store: dict[str, tuple[float, Any]] = {}

    def get(self, key: str) -> Any | None:
        entry = self._store.get(key)
        if not entry:
            return None
        expires_at, value = entry
        if time.monotonic() >= expires_at:
            self._store.pop(key, None)
            return None
        return value

    def set(self, key: str, value: Any) -> None:
        now = time.monotonic()
        if len(self._store) >= self._max_entries:
            expired = [k for k, (exp, _) in self._store.items() if now >= exp]
            for k in expired:
                self._store.pop(k, None)
            if len(self._store) >= self._max_entries:
                self._store.pop(next(iter(self._store)), None)
        self._store[key] = (now + self._ttl, value)

    def clear(self) -> None:
        self._store.clear()
