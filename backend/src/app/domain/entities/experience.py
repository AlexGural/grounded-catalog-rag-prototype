from dataclasses import dataclass
from typing import final

from app.domain.value_objects.category import Category
from app.domain.value_objects.coordinates import Coordinates
from app.domain.value_objects.date_range import DateRange
from app.domain.value_objects.price import Price


@final
@dataclass(frozen=True)
class Experience:
    id: int
    title: str
    category: Category
    city: str
    venue: str
    date_range: DateRange
    description: str
    price_from: Price
    coordinates: Coordinates

    def __post_init__(self) -> None:
        if not self.title.strip():
            raise ValueError("Experience title must not be empty")
