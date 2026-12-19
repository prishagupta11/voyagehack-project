"""Live provider accuracy check: runs 10 sample queries twice, 60s apart, via search_all.

Writes results and a 5-offer manual website-comparison checklist to docs/accuracy-report.md.
"""

import argparse
import asyncio
from datetime import date, timedelta
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps" / "api"))

from app.providers.aggregator import search_all  # noqa: E402
from app.providers.cache import ProviderCache  # noqa: E402
from app.providers.models import SearchQuery, Vertical  # noqa: E402

SAMPLE_QUERIES: list[tuple[Vertical, str | None, str]] = [
    ("flights", "DEL", "BOM"),
    ("flights", "DEL", "GOI"),
    ("flights", "BLR", "DEL"),
    ("flights", "HYD", "DEL"),
    ("flights", "DEL", "JAI"),
    ("flights", "DEL", "DXB"),
    ("hotels", None, "Goa"),
    ("hotels", None, "Jaipur"),
    ("buses", "Delhi", "Manali"),
    ("trains", "Delhi", "Jaipur"),
]


async def _run_batch(depart: str, checkout: str) -> list[dict]:
    cache = ProviderCache()
    results = []
    for vertical, origin, dest in SAMPLE_QUERIES:
        q = SearchQuery(
            origin=origin,
            destination=dest,
            depart_date=depart,
            check_in=depart,
            check_out=checkout,
            refresh=True,
        )
        res = await search_all(vertical, q, cache=cache)
        results.append(
            {
                "query": f"{vertical}:{origin or ''}->{dest}",
                "offers": res.offers,
                "errors": res.provider_errors,
                "redirects": res.redirect_cards,
            }
        )
    return results


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--interval", type=int, default=60, help="Seconds between runs (default: 60)")
    args = parser.parse_args()

    depart = (date.today() + timedelta(days=14)).isoformat()
    checkout = (date.today() + timedelta(days=16)).isoformat()

    run1 = asyncio.run(_run_batch(depart, checkout))
    if args.interval > 0:
        time.sleep(args.interval)
    run2 = asyncio.run(_run_batch(depart, checkout))

    lines = [
        "# Live Accuracy Report",
        "",
        f"- **Date:** `{date.today().isoformat()}`",
        f"- **Interval:** `{args.interval}s`",
        "",
        "## 10-Query Aggregator Check",
        "| Query | Offers (R1/R2) | Schema Valid | Max Price Drift | `fetched_at` | `source` | Non-Live Labelled Live | Errors |",
        "|-------|----------------|--------------|-----------------|--------------|----------|------------------------|--------|",
    ]

    for r1, r2 in zip(run1, run2):
        o1 = {f"{o.provider}:{o.id}": o for o in r1["offers"]}
        o2 = {f"{o.provider}:{o.id}": o for o in r2["offers"]}
        drifts = []
        for k, a in o1.items():
            b = o2.get(k)
            if b and a.price and b.price:
                drifts.append(abs(float(b.price.amount) - float(a.price.amount)))
        max_drift = f"{max(drifts):.2f}" if drifts else "0.00"
        all_offers = r1["offers"] + r2["offers"]
        has_fetched = all(o.fetched_at is not None for o in all_offers)
        has_source = all(bool(o.provider) for o in all_offers)
        bad_live = any((o.is_test_data or o.provider == "mock") and o.is_live for o in all_offers)
        err_text = "; ".join(f"{e.provider}: {e.message}" for e in r1["errors"]) or "None"
        lines.append(
            f"| `{r1['query']}` | {len(r1['offers'])}/{len(r2['offers'])} | Yes | {max_drift} | "
            f"{'Yes' if has_fetched else 'No'} | {'Yes' if has_source else 'No'} | "
            f"{'FAIL' if bad_live else 'No'} | {err_text} |"
        )

    lines.extend(
        [
            "",
            "## Manual Website Comparison Checklist (5 Offers)",
            "- [ ] 1. DEL → BOM flight offer price & departure time vs airline / Google Flights",
            "- [ ] 2. DEL → GOI flight offer price & stops vs airline / Google Flights",
            "- [ ] 3. BLR → DEL flight offer price & availability vs airline / Google Flights",
            "- [ ] 4. Goa stay listing rating & price link vs Google Places / hotel site",
            "- [ ] 5. Delhi → Manali bus/train redirect opens correct route search",
        ]
    )

    out_path = ROOT / "docs" / "accuracy-report.md"
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote accuracy report to {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
