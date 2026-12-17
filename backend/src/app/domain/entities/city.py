from dataclasses import dataclass
from typing import final

from app.domain.value_objects.coordinates import Coordinates


@final
@dataclass(frozen=True)
class City:
    id: int
    name: str
    coordinates: Coordinates

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("City name must not be empty")
