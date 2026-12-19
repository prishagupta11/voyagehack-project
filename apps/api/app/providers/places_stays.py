from datetime import datetime, timezone
from typing import Any
from urllib.parse import quote_plus

from app.config import settings
from app.providers.models import SearchQuery, Vertical
from app.tools import maps

_CITY_COORDS: dict[str, tuple[float, float]] = {
    "goa": (15.4909, 73.8278),
    "jaipur": (26.9124, 75.7873),
    "manali": (32.2432, 77.1892),
    "delhi": (28.6139, 77.2090),
    "mumbai": (19.0760, 72.8777),
    "bengaluru": (12.9716, 77.5946),
    "bangalore": (12.9716, 77.5946),
    "bali": (-8.4095, 115.1889),
    "dubai": (25.2048, 55.2708),
    "paris": (48.8566, 2.3522),
    "tokyo": (35.6762, 139.6503),
}


class GooglePlacesStaysProvider:
    """Stay listings from Google Places API (rating, review count, photo reference, no room prices)."""

    name = "google_places"
    display_name = "Google Places"
    capabilities: set[Vertical] = {"hotels"}

    @property
    def is_live(self) -> bool:
        return bool(settings.google_maps_api_key.strip())

    def health(self) -> dict[str, Any]:
        return {
            "provider": self.name,
            "ok": self.is_live,
            "reason": None if self.is_live else "missing_google_maps_api_key",
            "is_live": self.is_live,
        }

    async def search(self, vertical: Vertical, query: SearchQuery) -> list[dict[str, Any]]:
        if vertical != "hotels":
            return []
        lat, lng = _CITY_COORDS.get(query.destination.strip().lower(), (20.5937, 78.9629))
        res = maps.search_places(f"hotels in {query.destination}", lat=lat, lng=lng, kind="lodging")
        now = datetime.now(timezone.utc)
        live = res.source == "google"
        listings: list[dict[str, Any]] = []
        for p in res.places[:8]:
            photo_ref = None
            place_url = f"https://www.google.com/maps/search/?api=1&query={quote_plus(p.name + ' ' + query.destination)}&query_place_id={quote_plus(p.place_id)}"
            try:
                det = maps.get_place_details(p.place_id)
                photo_ref = getattr(det, "photo_reference", None)
                if getattr(det, "website", None):
                    place_url = str(det.website)
            except Exception:
                pass
            listings.append(
                {
                    "id": p.place_id,
                    "vertical": "hotels",
                    "provider": self.name,
                    "kind": "listing",
                    "title": p.name,
                    "price": None,
                    "rating": p.rating,
                    "availability": "unknown",
                    "fetched_at": now,
                    "is_live": live,
                    "is_test_data": not live,
                    "booking_url": place_url,
                    "details": {
                        "area": query.destination,
                        "review_count": p.review_count,
                        "photo_reference": photo_ref,
                    },
                }
            )
        return listings
