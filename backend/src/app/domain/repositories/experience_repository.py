from datetime import date
from typing import Protocol

from app.domain.entities.experience import Experience
from app.domain.value_objects.category import Category
from app.domain.value_objects.coordinates import Coordinates
from app.domain.value_objects.price import Price


class ExperienceRepository(Protocol):
    async def search(
        self,
        *,
        semantic_embedding: list[float],
        category: Category | None,
        location: str | None,
        date_from: date | None,
        date_to: date | None,
        max_price: Price | None,
        reference_coordinates: Coordinates | None,
        max_distance_km: float | None,
        has_semantic_intent: bool,
        limit: int,
    ) -> list[Experience]:
        """Ranks by similarity within exact filters; `has_semantic_intent` picks the ranking."""
        ...
