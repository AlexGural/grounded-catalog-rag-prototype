from typing import Protocol

from app.domain.entities.city import City


class CityRepository(Protocol):
    async def find_by_name(self, name: str) -> City | None: ...
