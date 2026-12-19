from typing import Any
from urllib.parse import quote_plus

from app.providers.models import RedirectCard, SearchQuery, Vertical

# Unverified deep-link templates are marked verified=False and disabled by default.
REDIRECT_TEMPLATES: dict[str, dict[str, Any]] = {
    "google_flights": {
        "provider": "Google Flights",
        "verticals": {"flights"},
        "verified": True,
        "template": "https://www.google.com/travel/flights?q=Flights+to+{destination}+from+{origin}+on+{depart_date}",
    },
    "makemytrip": {
        "provider": "MakeMyTrip",
        "verticals": {"flights", "hotels", "buses", "trains"},
        "verified": False,
        "template": "https://www.makemytrip.com/",
    },
    "redbus": {
        "provider": "redBus",
        "verticals": {"buses"},
        "verified": False,
        "template": "https://www.redbus.in/",
    },
    "agoda": {
        "provider": "Agoda",
        "verticals": {"hotels"},
        "verified": False,
        "template": "https://www.agoda.com/",
    },
}


def build_redirect_cards(
    vertical: Vertical,
    query: SearchQuery,
    include_unverified: bool = False,
) -> list[RedirectCard]:
    """Build external search redirect cards for a vertical without inventing prices."""
    cards: list[RedirectCard] = []
    origin = quote_plus(query.origin or "India")
    dest = quote_plus(query.destination)
    depart = quote_plus(query.depart_date or query.check_in or "")
    for cfg in REDIRECT_TEMPLATES.values():
        if vertical not in cfg["verticals"]:
            continue
        if not cfg["verified"] and not include_unverified:
            continue
        url = cfg["template"].format(origin=origin, destination=dest, depart_date=depart)
        cards.append(
            RedirectCard(
                provider=cfg["provider"],
                vertical=vertical,
                title=f"Check price on {cfg['provider']}",
                url=url,
                verified=bool(cfg["verified"]),
            )
        )
    return cards
