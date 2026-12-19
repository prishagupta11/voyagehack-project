from datetime import datetime, timezone
from typing import Any

_OPTION_TOOLS = {
    "search_flights": ("flights", "Flight options"),
    "search_hotels": ("hotels", "Stay options"),
    "search_buses": ("buses", "Bus options"),
    "search_trains": ("trains", "Train options"),
    "search_transfers": ("transfer", "Transfer options"),
    "search_activities": ("activity", "Activity options"),
    "compare_options": ("hotels", "Compared options"),
    "recommend_destinations": ("destination", "Destination ideas"),
}


def _minutes_ago(fetched_at: Any) -> int:
    if not fetched_at:
        return 0
    try:
        dt = datetime.fromisoformat(str(fetched_at).replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return max(0, int((datetime.now(timezone.utc) - dt).total_seconds() // 60))
    except Exception:
        return 0


def _normalize_option(item: dict[str, Any], kind_hint: str, idx: int, stale: bool = False) -> dict[str, Any]:
    details = item.get("details") if isinstance(item.get("details"), dict) else {}
    raw_price = item.get("price")
    if isinstance(raw_price, dict):
        price_amount = raw_price.get("amount")
        currency = raw_price.get("currency", "INR")
    else:
        price_amount = raw_price
        currency = item.get("currency", "INR")

    is_live = bool(item.get("is_live", False))
    is_test_data = bool(item.get("is_test_data", False))
    offer_kind = str(item.get("kind") or "offer")
    booking_url = item.get("booking_url")
    availability = str(item.get("availability") or ("available" if item.get("available", True) else "sold_out"))
    return {
        "id": str(item.get("id") or item.get("place_id") or f"opt-{idx}"),
        "kind": item.get("vertical") or item.get("category") or kind_hint,
        "offer_kind": offer_kind,
        "title": item.get("title") or item.get("name") or item.get("destination") or "Option",
        "subtitle": (
            details.get("area")
            or details.get("airline")
            or item.get("provider")
            or item.get("location")
            or item.get("why")
            or ""
        ),
        "price": str(price_amount) if price_amount is not None else None,
        "currency": currency,
        "times": details.get("times") or details.get("departure_time"),
        "duration_minutes": item.get("duration_minutes") or details.get("duration_min") or details.get("duration_minutes"),
        "stops": item.get("stops") if item.get("stops") is not None else details.get("stops"),
        "rating": item.get("rating") if item.get("rating") is not None else details.get("rating"),
        "availability": availability,
        "is_live": is_live,
        "is_test_data": is_test_data,
        "is_redirect": False,
        "stale": stale,
        "source": "test_data" if is_test_data else ("live" if is_live else str(item.get("source") or "simulated")),
        "updated_minutes_ago": _minutes_ago(item.get("fetched_at")),
        "action_label": ("View on provider" if offer_kind == "listing" else "Book") if (is_live and booking_url) else None,
        "action_url": booking_url if is_live else None,
    }


def _normalize_redirect(card: dict[str, Any], idx: int) -> dict[str, Any]:
    return {
        "id": f"redirect-{idx}-{card.get('provider', 'ext')}",
        "kind": card.get("vertical") or "external",
        "title": card.get("title") or f"Check price on {card.get('provider', 'provider')}",
        "subtitle": f"External search · {card.get('provider', '')}",
        "price": None,
        "currency": "INR",
        "availability": "unknown",
        "is_live": True,
        "is_redirect": True,
        "stale": False,
        "source": "external",
        "updated_minutes_ago": 0,
        "action_label": card.get("title") or f"Check price on {card.get('provider', 'provider')}",
        "action_url": card.get("url"),
    }


def build_ui_blocks(tool_name: str, res: Any) -> list[dict[str, Any]]:
    """Build typed ui_blocks payloads from structured tool results."""
    if isinstance(res, dict) and "error" in res:
        return []

    if tool_name in _OPTION_TOOLS:
        kind_hint, heading = _OPTION_TOOLS[tool_name]
        stale = bool(res.get("stale", False)) if isinstance(res, dict) else False
        raw_list: list[Any] = []
        redirects: list[Any] = []
        provider_errors: list[Any] = []
        if isinstance(res, list):
            raw_list = res
        elif isinstance(res, dict):
            redirects = res.get("redirect_cards") or []
            provider_errors = res.get("provider_errors") or []
            for key in ("offers", "options", "destinations", "results", "items"):
                if isinstance(res.get(key), list):
                    raw_list = res[key]
                    break
        items = [
            _normalize_option(x, kind_hint, i, stale=stale)
            for i, x in enumerate(raw_list)
            if isinstance(x, dict)
        ]
        if not items and redirects:
            items = [_normalize_redirect(c, i) for i, c in enumerate(redirects) if isinstance(c, dict)]
        block: dict[str, Any] = {
            "type": "options",
            "title": heading,
            "items": items,
            "stale": stale,
        }
        if provider_errors:
            block["provider_errors"] = provider_errors
        return [block]

    if tool_name == "build_itinerary" and isinstance(res, dict):
        items = res.get("items") or []
        if isinstance(items, list) and items:
            return [{"type": "itinerary_day", "title": "Itinerary", "items": items}]

    if tool_name == "estimate_trip_cost" and isinstance(res, dict):
        return [{"type": "summary", "title": "Trip Cost Estimate", "summary": res}]

    return []
