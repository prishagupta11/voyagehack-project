from typing import Any

_OPTION_TOOLS = {
    "search_flights": ("flight", "Flight options"),
    "search_hotels": ("hotel", "Stay options"),
    "search_transfers": ("transfer", "Transfer options"),
    "search_activities": ("activity", "Activity options"),
    "compare_options": ("hotel", "Compared options"),
    "recommend_destinations": ("destination", "Destination ideas"),
}


def _normalize_option(item: dict[str, Any], kind_hint: str, idx: int) -> dict[str, Any]:
    details = item.get("details") if isinstance(item.get("details"), dict) else {}
    return {
        "id": str(item.get("id") or item.get("place_id") or f"opt-{idx}"),
        "kind": item.get("category") or kind_hint,
        "title": item.get("title") or item.get("name") or item.get("destination") or "Option",
        "subtitle": (
            details.get("area")
            or details.get("airline")
            or item.get("location")
            or item.get("why")
            or item.get("destination")
            or ""
        ),
        "price": str(item["price"]) if item.get("price") is not None else None,
        "currency": item.get("currency", "INR"),
        "times": details.get("times") or details.get("departure_time"),
        "duration_minutes": details.get("duration_min") or details.get("duration_minutes"),
        "stops": details.get("stops"),
        "rating": item.get("rating") if item.get("rating") is not None else details.get("rating"),
        "availability": "Available" if item.get("available", True) else "Unavailable",
        "source": item.get("source", "simulated"),
        "updated_minutes_ago": 0,
        "action_label": "Select (Phase 12)",
        "action_url": None,
    }


def build_ui_blocks(tool_name: str, res: Any) -> list[dict[str, Any]]:
    """Build typed ui_blocks payloads from structured tool results."""
    if isinstance(res, dict) and "error" in res:
        return []

    if tool_name in _OPTION_TOOLS:
        kind_hint, heading = _OPTION_TOOLS[tool_name]
        raw_list: list[Any] = []
        if isinstance(res, list):
            raw_list = res
        elif isinstance(res, dict):
            for key in ("offers", "options", "destinations", "results", "items"):
                if isinstance(res.get(key), list):
                    raw_list = res[key]
                    break
        items = [
            _normalize_option(x, kind_hint, i) for i, x in enumerate(raw_list) if isinstance(x, dict)
        ]
        return [{"type": "options", "title": heading, "items": items}]

    if tool_name == "build_itinerary" and isinstance(res, dict):
        items = res.get("items") or []
        if isinstance(items, list) and items:
            return [{"type": "itinerary_day", "title": "Itinerary", "items": items}]

    if tool_name == "estimate_trip_cost" and isinstance(res, dict):
        return [{"type": "summary", "title": "Trip Cost Estimate", "summary": res}]

    return []
