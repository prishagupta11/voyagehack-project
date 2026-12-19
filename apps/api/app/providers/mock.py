from datetime import datetime, timezone
from typing import Any

from app.providers.models import SearchQuery, Vertical
from app.tools.mock_provider import MockProvider


class MockSearchProvider:
    """Adapter exposing seeded MockProvider as a non-live TravelSearchProvider."""

    name = "mock"
    display_name = "Simulated Demo"
    capabilities: set[Vertical] = {"flights", "hotels", "buses", "trains"}
    is_live = False

    def __init__(self, inner: MockProvider | None = None) -> None:
        self._inner = inner or MockProvider()

    async def search(self, vertical: Vertical, query: SearchQuery) -> list[dict[str, Any]]:
        now = datetime.now(timezone.utc)
        if vertical == "flights":
            raw = self._inner.search_flights(
                origin=query.origin or "DEL",
                destination=query.destination,
                depart_date=query.depart_date or "2026-12-20",
                travellers=query.travellers,
            )
            return [self._map_offer(o.model_dump(mode="json"), vertical, now) for o in raw]

        if vertical == "hotels":
            raw = self._inner.search_hotels(
                destination=query.destination,
                check_in=query.check_in or query.depart_date or "2026-12-20",
                check_out=query.check_out or query.return_date or "2026-12-22",
                guests=query.travellers,
            )
            return [self._map_offer(o.model_dump(mode="json"), vertical, now) for o in raw]

        if vertical == "buses":
            return [
                {
                    "id": f"bus-{query.destination.lower()}-1",
                    "vertical": "buses",
                    "provider": self.name,
                    "title": f"Volvo AC Sleeper {query.origin or 'Delhi'} -> {query.destination}",
                    "price": {"amount": "1450.00", "currency": "INR"},
                    "duration_minutes": 660,
                    "stops": 0,
                    "rating": 4.2,
                    "availability": "available",
                    "fetched_at": now,
                    "is_live": False,
                    "booking_url": None,
                    "details": {"operator": "HRTC Volvo", "simulated": True},
                }
            ]

        return [
            {
                "id": f"trn-{query.destination.lower()}-1",
                "vertical": "trains",
                "provider": self.name,
                "title": f"Vande Bharat / Express {query.origin or 'Delhi'} -> {query.destination}",
                "price": {"amount": "1850.00", "currency": "INR"},
                "duration_minutes": 420,
                "stops": 2,
                "rating": 4.5,
                "availability": "limited",
                "fetched_at": now,
                "is_live": False,
                "booking_url": None,
                "details": {"class": "3A / Chair Car", "simulated": True},
            }
        ]

    @staticmethod
    def _map_offer(raw: dict[str, Any], vertical: Vertical, now: datetime) -> dict[str, Any]:
        details = raw.get("details") if isinstance(raw.get("details"), dict) else {}
        return {
            "id": raw["id"],
            "vertical": vertical,
            "provider": "mock",
            "title": raw.get("title", ""),
            "price": {"amount": raw["price"], "currency": raw.get("currency", "INR")},
            "duration_minutes": details.get("duration_min"),
            "stops": details.get("stops"),
            "rating": details.get("rating"),
            "availability": "available",
            "fetched_at": now,
            "is_live": False,
            "booking_url": None,
            "details": details,
        }

    def health(self) -> dict[str, Any]:
        return {"provider": self.name, "ok": True, "is_live": False}
