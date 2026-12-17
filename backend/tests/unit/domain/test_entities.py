from datetime import date
from decimal import Decimal

import pytest

from app.domain.entities.experience import Experience
from app.domain.entities.hotel import Hotel
from app.domain.entities.hotel_addon import HotelAddon
from app.domain.value_objects.category import Category
from app.domain.value_objects.coordinates import Coordinates
from app.domain.value_objects.date_range import DateRange
from app.domain.value_objects.price import Price

_COORDINATES = Coordinates(latitude=48.2667, longitude=7.7217)
_DATE_RANGE = DateRange(date_from=date(2026, 1, 1), date_to=date(2026, 12, 31))
_PRICE = Price(amount=Decimal("50.00"))


def test_experience_rejects_blank_title() -> None:
    with pytest.raises(ValueError, match="title"):
        Experience(
            id=1,
            title="   ",
            category=Category.FREIZEITPARK,
            city="Rust",
            venue="Europa-Park",
            date_range=_DATE_RANGE,
            description="",
            price_from=_PRICE,
            coordinates=_COORDINATES,
        )


def test_hotel_rejects_blank_name() -> None:
    with pytest.raises(ValueError, match="name"):
        Hotel(id=1, name="", city="Rust", coordinates=_COORDINATES, description="")


def test_hotel_addon_rejects_blank_name() -> None:
    with pytest.raises(ValueError, match="name"):
        HotelAddon(id=1, hotel_id=1, name="", description="", price=_PRICE)
