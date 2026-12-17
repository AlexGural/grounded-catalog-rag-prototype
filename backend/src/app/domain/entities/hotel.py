from dataclasses import dataclass
from typing import final

from app.domain.value_objects.coordinates import Coordinates


@final
@dataclass(frozen=True)
class Hotel:
    id: int
    name: str
    city: str
    coordinates: Coordinates
    description: str

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("Hotel name must not be empty")
