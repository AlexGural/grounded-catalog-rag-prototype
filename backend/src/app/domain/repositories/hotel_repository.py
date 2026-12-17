from typing import Protocol

from app.domain.entities.hotel import Hotel
from app.domain.value_objects.coordinates import Coordinates


class HotelRepository(Protocol):
    async def get_by_id(self, hotel_id: int) -> Hotel | None: ...
    async def list_all(self) -> list[Hotel]: ...
    async def nearest_to(self, *, reference: Coordinates, limit: int) -> list[Hotel]:
        """The `limit` closest hotels to `reference`, ordered by real distance —
        a bounded selection, never the whole catalogue."""
        ...

    async def search_by_vibe(
        self, *, semantic_embedding: list[float], exclude_hotel_id: int | None, limit: int
    ) -> list[Hotel]:
        """Vector search over hotel name+description for a free-text vibe or
        location description — not scoped to a single hotel like `AddonRepository`."""
        ...
