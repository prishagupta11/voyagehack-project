# Adding a Travel Provider (RedBus, Agoda, or Custom)

Providers implement `TravelSearchProvider` (`apps/api/app/providers/base.py`) and are registered in `apps/api/app/providers/registry.py`. Adding a new partner integration takes **one file + one registry line**.

## 1. Create the provider module
Create `apps/api/app/providers/<name>.py` implementing:
- `name: str` (e.g. `"redbus"`, `"agoda"`)
- `display_name: str` (e.g. `"redBus"`, `"Agoda"`)
- `capabilities: set[Vertical]` (subset of `{"flights", "hotels", "buses", "trains"}`)
- `is_live: bool`
- `async def search(self, vertical: Vertical, query: SearchQuery) -> list[dict[str, Any]]` returning `Offer`-compatible dicts using `httpx.AsyncClient`
- `def health(self) -> dict[str, Any]` returning `{"provider": self.name, "ok": False, "reason": "missing_credentials"}` when partner keys are absent

Example skeleton for `apps/api/app/providers/redbus.py`:
```python
from app.config import settings
from app.providers.models import SearchQuery, Vertical

class RedBusProvider:
    name = "redbus"
    display_name = "redBus"
    capabilities: set[Vertical] = {"buses"}
    is_live = True

    def health(self) -> dict:
        ok = bool(settings.redbus_api_key)
        return {"provider": self.name, "ok": ok, "is_live": self.is_live}

    async def search(self, vertical: Vertical, query: SearchQuery) -> list[dict]:
        if not settings.redbus_api_key or vertical != "buses":
            return []
        # Call partner API with httpx.AsyncClient and map to Offer dicts
        return []
```

## 2. Register in `apps/api/app/providers/registry.py`
Add one line:
```python
register_provider(RedBusProvider())
```
And add any partner credentials to `Settings` (`apps/api/app/config.py`) and `.env.example` (never hard-code secrets or log them).
