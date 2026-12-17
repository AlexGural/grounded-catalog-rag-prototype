from collections.abc import Sequence
from typing import Protocol

from app.domain.entities.hotel_addon import HotelAddon


class AddonRepository(Protocol):
    async def search_for_hotel(
        self,
        *,
        hotel_id: int,
        semantic_embedding: list[float],
        limit: int,
    ) -> list[HotelAddon]:
        """Vector search scoped to a single hotel's add-ons."""
        ...

    async def search_for_hotels(
        self,
        *,
        hotel_ids: Sequence[int],
        semantic_embedding: list[float],
        limit_per_hotel: int,
    ) -> list[HotelAddon]:
        """The batched counterpart of `search_for_hotel`: top `limit_per_hotel`
        add-ons for *each* hotel in one query, returned flat. Callers group by
        `HotelAddon.hotel_id`."""
        ...

    async def top_for_hotel(self, *, hotel_id: int, limit: int) -> list[HotelAddon]:
        """No user input yet — a simple ordering, not a similarity search."""
        ...
