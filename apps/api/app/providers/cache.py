from datetime import datetime, timezone
import time

from app.providers.models import SearchQuery, SearchResult, Vertical

DEFAULT_TTL_SECONDS = 300.0


def normalize_cache_key(vertical: Vertical, query: SearchQuery) -> str:
    origin = (query.origin or "").strip().lower()
    dest = query.destination.strip().lower()
    start = (query.depart_date or query.check_in or "").strip()
    end = (query.return_date or query.check_out or "").strip()
    return f"{vertical}|{origin}|{dest}|{start}|{end}|{query.travellers}"


class ProviderCache:
    """In-memory 5-minute TTL dict cache for aggregated provider results."""

    def __init__(self, ttl_seconds: float = DEFAULT_TTL_SECONDS) -> None:
        self.ttl_seconds = ttl_seconds
        self._store: dict[str, tuple[float, SearchResult]] = {}

    def get(self, key: str) -> SearchResult | None:
        entry = self._store.get(key)
        if not entry:
            return None
        stored_at, result = entry
        if time.monotonic() - stored_at >= self.ttl_seconds:
            self._store.pop(key, None)
            return None
        age = (datetime.now(timezone.utc) - result.fetched_at).total_seconds()
        return result.model_copy(update={"cache_hit": True, "stale": age > self.ttl_seconds})

    def set(self, key: str, result: SearchResult) -> None:
        self._store[key] = (time.monotonic(), result)

    def clear(self) -> None:
        self._store.clear()


provider_cache = ProviderCache()
