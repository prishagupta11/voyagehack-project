from app.config import settings
from app.providers.amadeus import AmadeusProvider
from app.providers.base import TravelSearchProvider
from app.providers.mock import MockSearchProvider
from app.providers.models import Vertical
from app.providers.places_stays import GooglePlacesStaysProvider

PROVIDERS: dict[str, TravelSearchProvider] = {}


def register_provider(provider: TravelSearchProvider) -> None:
    """Register a provider instance in the plain dict registry."""
    PROVIDERS[provider.name] = provider


register_provider(MockSearchProvider())
register_provider(AmadeusProvider())
register_provider(GooglePlacesStaysProvider())


def get_enabled_providers(vertical: Vertical | None = None) -> list[TravelSearchProvider]:
    """Return enabled, configured providers from config."""
    configured = {p.strip().lower() for p in settings.enabled_providers.split(",") if p.strip()}
    out: list[TravelSearchProvider] = []
    for name, prov in PROVIDERS.items():
        if name == "mock":
            if not (settings.demo_mode or "mock" in configured):
                continue
        elif name == "amadeus":
            if not getattr(prov, "is_configured", False):
                continue
            if configured and "amadeus" not in configured:
                continue
        elif name == "google_places":
            if not (settings.google_maps_api_key.strip() or settings.demo_mode or "google_places" in configured):
                continue
            if configured and "google_places" not in configured:
                continue
        elif configured and name.lower() not in configured:
            continue
        if vertical is not None and vertical not in prov.capabilities:
            continue
        out.append(prov)
    return out
