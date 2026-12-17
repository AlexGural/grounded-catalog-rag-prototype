from dataclasses import dataclass
from typing import final

from app.domain.value_objects.price import Price


@final
@dataclass(frozen=True)
class HotelAddon:
    id: int
    hotel_id: int
    name: str
    description: str
    price: Price

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("HotelAddon name must not be empty")
