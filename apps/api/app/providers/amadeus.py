from datetime import datetime, timedelta, timezone
import re
import time
from typing import Any

import httpx

from app.config import settings
from app.providers.models import SearchQuery, Vertical
from app.providers.redirects import build_redirect_cards

_DURATION_RE = re.compile(r"PT(?:(\d+)H)?(?:(\d+)M)?")


def _parse_iso_duration(val: str | None) -> int | None:
    if not val:
        return None
    m = _DURATION_RE.fullmatch(val.strip())
    if not m:
        return None
    return int(m.group(1) or 0) * 60 + int(m.group(2) or 0)


class AmadeusProvider:
    """Amadeus Self-Service adapter (flights, hotels) using httpx and OAuth2 client_credentials."""

    name = "amadeus"
    display_name = "Amadeus"
    capabilities: set[Vertical] = {"flights", "hotels"}

    def __init__(self, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self._transport = transport
        self._token: str | None = None
        self._token_expires_at: float = 0.0

    @property
    def is_live(self) -> bool:
        return settings.amadeus_env.strip().lower() == "production"

    @property
    def is_configured(self) -> bool:
        return bool(settings.amadeus_client_id.strip() and settings.amadeus_client_secret.strip())

    def _base_url(self) -> str:
        return "https://api.amadeus.com" if self.is_live else "https://test.api.amadeus.com"

    def health(self) -> dict[str, Any]:
        if not self.is_configured:
            return {"provider": self.name, "ok": False, "reason": "missing_credentials", "is_live": self.is_live}
        return {"provider": self.name, "ok": True, "env": settings.amadeus_env, "is_live": self.is_live}

    async def _get_token(self, client: httpx.AsyncClient) -> str:
        now = time.monotonic()
        if self._token and now < self._token_expires_at:
            return self._token
        resp = await client.post(
            f"{self._base_url()}/v1/security/oauth2/token",
            data={
                "grant_type": "client_credentials",
                "client_id": settings.amadeus_client_id,
                "client_secret": settings.amadeus_client_secret,
            },
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        if resp.status_code == 429 or resp.status_code >= 500:
            raise RuntimeError(f"Amadeus auth HTTP {resp.status_code}")
        if resp.status_code != 200:
            raise RuntimeError(f"Amadeus auth failed (HTTP {resp.status_code})")
        body = resp.json()
        self._token = str(body["access_token"])
        ttl = max(30, int(body.get("expires_in", 1799)) - 30)
        self._token_expires_at = now + ttl
        return self._token

    async def _get_json(self, client: httpx.AsyncClient, path: str, params: dict[str, Any]) -> dict[str, Any]:
        token = await self._get_token(client)
        resp = await client.get(
            f"{self._base_url()}{path}",
            params=params,
            headers={"Authorization": f"Bearer {token}"},
        )
        if resp.status_code == 429:
            raise RuntimeError("Amadeus HTTP 429 rate limited")
        if resp.status_code >= 500:
            raise RuntimeError(f"Amadeus HTTP {resp.status_code}")
        if resp.status_code != 200:
            raise RuntimeError(f"Amadeus HTTP {resp.status_code}")
        return resp.json()

    async def search(self, vertical: Vertical, query: SearchQuery) -> list[dict[str, Any]]:
        if not self.is_configured or vertical not in self.capabilities:
            return []
        async with httpx.AsyncClient(timeout=settings.provider_timeout_seconds, transport=self._transport) as client:
            if vertical == "flights":
                return await self._search_flights(client, query)
            return await self._search_hotels(client, query)

    async def _search_flights(self, client: httpx.AsyncClient, query: SearchQuery) -> list[dict[str, Any]]:
        params: dict[str, Any] = {
            "originLocationCode": (query.origin or "DEL").upper()[:3],
            "destinationLocationCode": query.destination.upper()[:3],
            "departureDate": query.depart_date or "2026-12-20",
            "adults": query.travellers,
            "max": 10,
        }
        if query.return_date:
            params["returnDate"] = query.return_date
        body = await self._get_json(client, "/v2/shopping/flight-offers", params)
        now = datetime.now(timezone.utc)
        offers: list[dict[str, Any]] = []
        flight_redirects = build_redirect_cards("flights", query)
        live_url = flight_redirects[0].url if (self.is_live and flight_redirects) else None
        for item in body.get("data", []):
            price = item.get("price") or {}
            itins = item.get("itineraries") or []
            segs = itins[0].get("segments", []) if itins else []
            last_segs = itins[-1].get("segments", []) if itins else []
            first_seg = segs[0] if segs else {}
            last_seg = last_segs[-1] if last_segs else {}
            dep = first_seg.get("departure") or {}
            arr = last_seg.get("arrival") or {}
            carrier = first_seg.get("carrierCode", "")
            flight_no = first_seg.get("number", "")
            dep_raw = dep.get("at")
            arr_raw = arr.get("at")
            durations = [_parse_iso_duration(it.get("duration")) for it in itins]
            duration_min = sum(d for d in durations if d is not None) if any(d is not None for d in durations) else None
            total_stops = sum(max(0, len(it.get("segments", [])) - 1) for it in itins if it.get("segments")) if itins else None
            dep_dt = datetime.fromisoformat(dep_raw) if dep_raw else None
            if dep_dt and dep_dt.tzinfo is None:
                dep_dt = dep_dt.replace(tzinfo=timezone.utc)
            arr_dt = (
                dep_dt + timedelta(minutes=duration_min)
                if (dep_dt is not None and duration_min is not None and len(itins) == 1)
                else (datetime.fromisoformat(arr_raw) if arr_raw else None)
            )
            if arr_dt and arr_dt.tzinfo is None:
                arr_dt = arr_dt.replace(tzinfo=timezone.utc)
            local_times = (
                f"{dep_raw[11:16]} – {arr_raw[11:16]}"
                if (isinstance(dep_raw, str) and isinstance(arr_raw, str) and len(dep_raw) >= 16 and len(arr_raw) >= 16)
                else None
            )
            offers.append(
                {
                    "id": str(item.get("id", "")),
                    "vertical": "flights",
                    "provider": self.name,
                    "kind": "offer",
                    "title": f"{carrier} {flight_no} {dep.get('iataCode', '')} -> {arr.get('iataCode', '')}".strip(),
                    "price": {"amount": price.get("grandTotal") or price.get("total"), "currency": price.get("currency", "EUR")},
                    "depart_at": dep_dt,
                    "arrive_at": arr_dt,
                    "duration_minutes": duration_min,
                    "stops": total_stops,
                    "availability": "available",
                    "fetched_at": now,
                    "is_live": self.is_live,
                    "is_test_data": not self.is_live,
                    "booking_url": live_url,
                    "details": {"airline": carrier, "segments": sum(len(it.get("segments", [])) for it in itins), "times": local_times},
                }
            )
        return offers

    async def _search_hotels(self, client: httpx.AsyncClient, query: SearchQuery) -> list[dict[str, Any]]:
        city_code = query.destination.strip().upper()[:3]
        listed = await self._get_json(
            client,
            "/v1/reference-data/locations/hotels/by-city",
            {"cityCode": city_code, "radius": 20, "radiusUnit": "KM"},
        )
        hotel_ids = [h["hotelId"] for h in listed.get("data", [])[:5] if h.get("hotelId")]
        if not hotel_ids:
            return []
        body = await self._get_json(
            client,
            "/v3/shopping/hotel-offers",
            {
                "hotelIds": ",".join(hotel_ids),
                "adults": query.travellers,
                "checkInDate": query.check_in or query.depart_date or "2026-12-20",
                "checkOutDate": query.check_out or query.return_date or "2026-12-22",
            },
        )
        now = datetime.now(timezone.utc)
        offers: list[dict[str, Any]] = []
        for entry in body.get("data", []):
            hotel = entry.get("hotel") or {}
            first_offer = (entry.get("offers") or [{}])[0]
            price = first_offer.get("price") or {}
            offers.append(
                {
                    "id": str(first_offer.get("id") or hotel.get("hotelId") or ""),
                    "vertical": "hotels",
                    "provider": self.name,
                    "kind": "offer",
                    "title": hotel.get("name") or "Hotel",
                    "price": {"amount": price.get("total"), "currency": price.get("currency", "EUR")},
                    "availability": "available" if entry.get("available", True) else "sold_out",
                    "fetched_at": now,
                    "is_live": self.is_live,
                    "is_test_data": not self.is_live,
                    "booking_url": None,
                    "details": {"city_code": hotel.get("cityCode", city_code), "hotel_id": hotel.get("hotelId")},
                }
            )
        return offers
