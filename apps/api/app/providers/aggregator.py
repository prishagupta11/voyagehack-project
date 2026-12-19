import asyncio
from datetime import datetime, timezone
from decimal import Decimal
import logging
import re
from typing import Any

from app.config import settings
from app.providers.base import TravelSearchProvider
from app.providers.cache import ProviderCache, normalize_cache_key, provider_cache
from app.providers.currency import convert_to_inr
from app.providers.models import Offer, ProviderError, SearchQuery, SearchResult, Vertical
from app.providers.redirects import build_redirect_cards
from app.providers.registry import get_enabled_providers
from app.reliability import CircuitBreaker

logger = logging.getLogger(__name__)
_PROVIDER_BREAKERS: dict[str, CircuitBreaker] = {}
_SECRET_RE = re.compile(r"(?i)(api[_-]?key|token|secret|authorization|bearer)\s*[:=]\s*\S+")


def _breaker_for(name: str) -> CircuitBreaker:
    if name not in _PROVIDER_BREAKERS:
        _PROVIDER_BREAKERS[name] = CircuitBreaker()
    return _PROVIDER_BREAKERS[name]


def _redact(text: str) -> str:
    return _SECRET_RE.sub(r"\1=[REDACTED]", text)


async def _call_one(
    provider: TravelSearchProvider,
    vertical: Vertical,
    query: SearchQuery,
    timeout_seconds: float,
) -> tuple[list[Offer], int, ProviderError | None]:
    breaker = _breaker_for(provider.name)
    if breaker.is_open():
        return [], 0, ProviderError(provider=provider.name, message="Provider temporarily paused (circuit open)")

    last_err: str | None = None
    raw_items: list[dict[str, Any]] | None = None
    for attempt in range(2):
        try:
            raw_items = await asyncio.wait_for(
                provider.search(vertical, query),
                timeout=timeout_seconds,
            )
            breaker.record_success()
            last_err = None
            break
        except TimeoutError:
            last_err = f"Timed out after {timeout_seconds:.1f}s"
        except Exception as exc:
            last_err = _redact(str(exc)) or "Provider error"
        if attempt == 0:
            continue

    if last_err is not None or raw_items is None:
        breaker.record_failure()
        return [], 0, ProviderError(provider=provider.name, message=last_err or "Provider failed")

    valid: list[Offer] = []
    dropped = 0
    for item in raw_items:
        try:
            payload = item.model_dump() if hasattr(item, "model_dump") else dict(item)
            payload.setdefault("provider", provider.name)
            payload.setdefault("vertical", vertical)
            payload["is_live"] = bool(provider.is_live and payload.get("is_live", True))
            offer = Offer.model_validate(payload)
            converted_price, fx_meta = convert_to_inr(offer.price)
            if fx_meta:
                offer = offer.model_copy(
                    update={"price": converted_price, "details": {**offer.details, **fx_meta}}
                )
            valid.append(offer)
        except Exception:
            dropped += 1
    if dropped:
        logger.warning("Dropped %d invalid offers from provider %s", dropped, provider.name)
    return valid, dropped, None


async def search_all(
    vertical: Vertical,
    query: SearchQuery,
    providers: list[TravelSearchProvider] | None = None,
    cache: ProviderCache | None = None,
    timeout_seconds: float | None = None,
) -> SearchResult:
    """Query capable providers concurrently, validate/merge/dedupe/sort offers, or return redirects."""
    active_cache = cache if cache is not None else provider_cache
    key = normalize_cache_key(vertical, query)
    if not query.refresh:
        cached = active_cache.get(key)
        if cached is not None:
            return cached

    capable = providers if providers is not None else get_enabled_providers(vertical)
    timeout = timeout_seconds if timeout_seconds is not None else settings.provider_timeout_seconds
    now = datetime.now(timezone.utc)

    if not capable:
        return SearchResult(
            offers=[],
            provider_errors=[],
            redirect_cards=build_redirect_cards(vertical, query),
            fetched_at=now,
        )

    outcomes = await asyncio.gather(
        *(_call_one(p, vertical, query, timeout) for p in capable),
        return_exceptions=True,
    )

    merged: list[Offer] = []
    errors: list[ProviderError] = []
    dropped_total = 0
    for prov, outcome in zip(capable, outcomes):
        if isinstance(outcome, BaseException):
            errors.append(ProviderError(provider=prov.name, message=_redact(str(outcome))))
            continue
        offers, dropped, err = outcome
        merged.extend(offers)
        dropped_total += dropped
        if err:
            errors.append(err)

    seen: set[tuple[str, str]] = set()
    deduped: list[Offer] = []
    for offer in merged:
        sig = (offer.provider, offer.id)
        if sig in seen:
            continue
        seen.add(sig)
        deduped.append(offer)
    deduped.sort(key=lambda o: (0 if o.price else 1, o.price.amount if o.price else Decimal("0"), -(o.rating or 0.0)))

    redirects = build_redirect_cards(vertical, query) if not deduped else []
    result = SearchResult(
        offers=deduped,
        provider_errors=errors,
        redirect_cards=redirects,
        fetched_at=now,
        stale=False,
        cache_hit=False,
        dropped_invalid=dropped_total,
    )
    if deduped:
        active_cache.set(key, result)
    return result
