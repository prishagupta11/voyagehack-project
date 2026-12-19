"""Probe Amadeus Self-Service APIs (OAuth2, Flight Offers Search v2, Hotel List v1, Hotel Search v3).

Reads AMADEUS_CLIENT_ID, AMADEUS_CLIENT_SECRET, and AMADEUS_ENV (test|production) from .env / env.
Writes findings to docs/provider-findings.md without printing any secrets.
"""

from datetime import date, timedelta
import os
from pathlib import Path
import sys
import time

import httpx
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

DOMESTIC_ROUTES = [
    ("DEL", "BOM"),
    ("DEL", "GOI"),
    ("BLR", "DEL"),
    ("HYD", "DEL"),
    ("DEL", "JAI"),
]
INTERNATIONAL_ROUTES = [
    ("DEL", "DXB"),
    ("BOM", "SIN"),
    ("DEL", "BKK"),
]
HOTEL_CITIES = [
    ("GOI", "Goa"),
    ("JAI", "Jaipur"),
    ("KUU", "Manali / Kullu"),
    ("DEL", "Delhi"),
    ("BOM", "Mumbai"),
]


def _base_url(env_name: str) -> str:
    return "https://api.amadeus.com" if env_name == "production" else "https://test.api.amadeus.com"


def main() -> int:
    client_id = os.getenv("AMADEUS_CLIENT_ID", "").strip()
    client_secret = os.getenv("AMADEUS_CLIENT_SECRET", "").strip()
    env_name = os.getenv("AMADEUS_ENV", "test").strip().lower()
    base = _base_url(env_name)
    out_path = ROOT / "docs" / "provider-findings.md"

    if not client_id or not client_secret:
        report = "\n".join(
            [
                "# Amadeus Provider Probe Findings",
                "",
                f"- **Environment:** `{env_name}` (`{base}`)",
                "- **Status:** Live probe skipped — `AMADEUS_CLIENT_ID` and/or `AMADEUS_CLIENT_SECRET` are not configured in `.env` or environment.",
                "- **Note:** Per Amadeus Self-Service documentation, `test.api.amadeus.com` serves cached/sandbox test data (`is_live=false`), while `api.amadeus.com` serves production data.",
                "- **Configured routes to probe:**",
                f"  - Domestic (5): {', '.join(f'{a}-{b}' for a, b in DOMESTIC_ROUTES)}",
                f"  - International (3): {', '.join(f'{a}-{b}' for a, b in INTERNATIONAL_ROUTES)}",
                f"  - Hotel cities (5): {', '.join(f'{c} ({n})' for c, n in HOTEL_CITIES)}",
                "",
                "Run `python scripts/probe_amadeus.py` after setting `AMADEUS_CLIENT_ID` and `AMADEUS_CLIENT_SECRET` in `.env` to populate live counts and currencies.",
            ]
        )
        out_path.write_text(report + "\n", encoding="utf-8")
        print(f"Wrote unconfigured probe report to {out_path}")
        return 0

    depart = (date.today() + timedelta(days=14)).isoformat()
    checkin = (date.today() + timedelta(days=14)).isoformat()
    checkout = (date.today() + timedelta(days=16)).isoformat()

    lines = [
        "# Amadeus Provider Probe Findings",
        "",
        f"- **Environment:** `{env_name}` (`{base}`)",
        f"- **Probe date:** `{date.today().isoformat()}` (depart `{depart}`, stay `{checkin}` to `{checkout}`)",
        "",
        "## Flight Offers Search (`GET /v2/shopping/flight-offers`)",
        "| Route | Scope | Offers | Currencies | Sample Price | HTTP Status |",
        "|-------|-------|--------|------------|--------------|-------------|",
    ]

    rate_limits: list[str] = []
    errors: list[str] = []

    with httpx.Client(timeout=15.0) as client:
        tok_resp = client.post(
            f"{base}/v1/security/oauth2/token",
            data={
                "grant_type": "client_credentials",
                "client_id": client_id,
                "client_secret": client_secret,
            },
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        if tok_resp.status_code != 200:
            lines.append(f"\n**Auth error:** HTTP {tok_resp.status_code}")
            out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
            print(f"Auth failed with HTTP {tok_resp.status_code}")
            return 1
        token = tok_resp.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        for scope, routes in [("Domestic", DOMESTIC_ROUTES), ("International", INTERNATIONAL_ROUTES)]:
            for orig, dest in routes:
                r = client.get(
                    f"{base}/v2/shopping/flight-offers",
                    params={
                        "originLocationCode": orig,
                        "destinationLocationCode": dest,
                        "departureDate": depart,
                        "adults": 1,
                        "max": 5,
                    },
                    headers=headers,
                )
                if r.status_code == 429:
                    rate_limits.append(f"Flights {orig}-{dest}: HTTP 429")
                if r.status_code != 200:
                    errors.append(f"Flights {orig}-{dest}: HTTP {r.status_code}")
                    lines.append(f"| {orig}-{dest} | {scope} | 0 | - | - | {r.status_code} |")
                    continue
                data = r.json().get("data", [])
                currencies = sorted({o.get("price", {}).get("currency", "?") for o in data})
                sample = (
                    f"{data[0]['price']['total']} {data[0]['price']['currency']}"
                    if data and data[0].get("price")
                    else "-"
                )
                lines.append(
                    f"| {orig}-{dest} | {scope} | {len(data)} | {', '.join(currencies) or '-'} | {sample} | 200 |"
                )
                time.sleep(0.2)

        lines.extend(
            [
                "",
                "## Hotel Search (`GET /v1/reference-data/locations/hotels/by-city` + `GET /v3/shopping/hotel-offers`)",
                "| City | Code | Hotels Listed | Offers Returned | Currencies | HTTP Status |",
                "|------|------|---------------|-----------------|------------|-------------|",
            ]
        )

        for code, city in HOTEL_CITIES:
            r_list = client.get(
                f"{base}/v1/reference-data/locations/hotels/by-city",
                params={"cityCode": code, "radius": 20, "radiusUnit": "KM"},
                headers=headers,
            )
            if r_list.status_code != 200:
                if r_list.status_code == 429:
                    rate_limits.append(f"Hotel list {code}: HTTP 429")
                errors.append(f"Hotel list {code}: HTTP {r_list.status_code}")
                lines.append(f"| {city} | {code} | 0 | 0 | - | {r_list.status_code} |")
                continue
            hotels = r_list.json().get("data", [])
            ids = [h["hotelId"] for h in hotels[:5] if h.get("hotelId")]
            if not ids:
                lines.append(f"| {city} | {code} | {len(hotels)} | 0 | - | 200 (no IDs) |")
                continue
            r_off = client.get(
                f"{base}/v3/shopping/hotel-offers",
                params={
                    "hotelIds": ",".join(ids),
                    "adults": 1,
                    "checkInDate": checkin,
                    "checkOutDate": checkout,
                },
                headers=headers,
            )
            if r_off.status_code == 429:
                rate_limits.append(f"Hotel offers {code}: HTTP 429")
            if r_off.status_code != 200:
                errors.append(f"Hotel offers {code}: HTTP {r_off.status_code}")
                lines.append(f"| {city} | {code} | {len(hotels)} | 0 | - | {r_off.status_code} |")
                continue
            offers_data = r_off.json().get("data", [])
            currencies = sorted(
                {
                    off.get("price", {}).get("currency", "?")
                    for h in offers_data
                    for off in h.get("offers", [])
                }
            )
            lines.append(
                f"| {city} | {code} | {len(hotels)} | {len(offers_data)} | {', '.join(currencies) or '-'} | 200 |"
            )
            time.sleep(0.2)

    lines.extend(
        [
            "",
            "## Observations",
            f"- **Market vs sandbox pricing:** `{'Sandbox/test data (is_live=false)' if env_name != 'production' else 'Production live data (is_live=true)'}`",
            f"- **Rate limits observed:** {', '.join(rate_limits) if rate_limits else 'None'}",
            f"- **Errors:** {', '.join(errors) if errors else 'None'}",
        ]
    )
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote live probe report to {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
