from typing import Any, Protocol, runtime_checkable

from app.providers.models import SearchQuery, Vertical


@runtime_checkable
class TravelSearchProvider(Protocol):
    name: str
    display_name: str
    capabilities: set[Vertical]
    is_live: bool

    async def search(self, vertical: Vertical, query: SearchQuery) -> list[dict[str, Any]]: ...

    def health(self) -> dict[str, Any]: ...
