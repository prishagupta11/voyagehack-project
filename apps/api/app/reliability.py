import time


class CircuitBreaker:
    """Plain-counter circuit breaker with monotonic cooldown."""

    def __init__(self, failure_threshold: int = 3, reset_seconds: float = 60.0) -> None:
        self._threshold = failure_threshold
        self._reset_seconds = reset_seconds
        self._failures = 0
        self._opened_at: float | None = None

    def is_open(self) -> bool:
        if self._opened_at is None:
            return False
        if time.monotonic() - self._opened_at >= self._reset_seconds:
            self._opened_at = None
            self._failures = 0
            return False
        return True

    def record_success(self) -> None:
        self._failures = 0
        self._opened_at = None

    def record_failure(self) -> None:
        self._failures += 1
        if self._failures >= self._threshold:
            self._opened_at = time.monotonic()

    def reset(self) -> None:
        self._failures = 0
        self._opened_at = None


class RateLimiter:
    """Plain sliding-window per-user rate limiter."""

    def __init__(self, max_per_minute: int = 20) -> None:
        self._max = max_per_minute
        self._hits: dict[str, list[float]] = {}

    def allow(self, key: str, limit: int | None = None) -> bool:
        cap = limit if limit is not None else self._max
        now = time.monotonic()
        cutoff = now - 60.0
        timestamps = [t for t in self._hits.get(key, []) if t > cutoff]
        if len(timestamps) >= cap:
            self._hits[key] = timestamps
            return False
        timestamps.append(now)
        self._hits[key] = timestamps
        return True

    def clear(self) -> None:
        self._hits.clear()


class TripCallCap:
    """Plain counter capping external Maps calls per trip."""

    def __init__(self) -> None:
        self._counts: dict[str, int] = {}

    def try_consume(self, trip_id: str | None, cap: int) -> bool:
        if not trip_id:
            return True
        count = self._counts.get(trip_id, 0)
        if count >= cap:
            return False
        self._counts[trip_id] = count + 1
        return True

    def clear(self) -> None:
        self._counts.clear()


maps_breaker = CircuitBreaker()
gemini_breaker = CircuitBreaker()
chat_rate_limiter = RateLimiter()
maps_trip_cap = TripCallCap()
