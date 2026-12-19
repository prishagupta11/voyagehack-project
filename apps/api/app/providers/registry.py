from app.config import settings
from app.providers.base import TravelSearchProvider
from app.providers.mock import MockSearchProvider
from app.providers.models import Vertical

PROVIDERS: dict[str, TravelSearchProvider] = {}


def register_provider(provider: TravelSearchProvider) -> None:
    """Register a provider instance in the plain dict registry."""
    PROVIDERS[provider.name] = provider


register_provider(MockSearchProvider())


def get_enabled_providers(vertical: Vertical | None = None) -> list[TravelSearchProvider]:
    """Return enabled providers from config, gating mock behind DEMO_MODE=1 or explicit opt-in."""
    configured = {p.strip().lower() for p in settings.enabled_providers.split(",") if p.strip()}
    out: list[TravelSearchProvider] = []
    for name, prov in PROVIDERS.items():
        if name == "mock":
            if not (settings.demo_mode or "mock" in configured):
                continue
        elif configured and name.lower() not in configured:
            continue
        if vertical is not None and vertical not in prov.capabilities:
            continue
        out.append(prov)
    return out
