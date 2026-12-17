import pytest
from tests.unit.application.fakes import FakeHotelRepository

from app.application.use_cases.list_hotels_use_case import ListHotelsUseCase
from app.domain.entities.hotel import Hotel
from app.domain.value_objects.coordinates import Coordinates

_BERLIN_HOTEL = Hotel(
    id=1,
    name="Berlin Grand Hotel",
    city="Berlin",
    coordinates=Coordinates(52.52, 13.405),
    description="",
)
_MUNICH_HOTEL = Hotel(
    id=2,
    name="Munich Plaza",
    city="Munich",
    coordinates=Coordinates(48.1351, 11.582),
    description="",
)


@pytest.mark.asyncio
async def test_returns_a_summary_per_hotel() -> None:
    use_case = ListHotelsUseCase(
        hotel_repository=FakeHotelRepository({1: _BERLIN_HOTEL, 2: _MUNICH_HOTEL})
    )

    summaries = await use_case.execute()

    assert {s.id for s in summaries} == {1, 2}
    berlin = next(s for s in summaries if s.id == 1)
    assert berlin.name == "Berlin Grand Hotel"
    assert berlin.city == "Berlin"


@pytest.mark.asyncio
async def test_empty_catalog_returns_empty_list() -> None:
    use_case = ListHotelsUseCase(hotel_repository=FakeHotelRepository({}))

    assert await use_case.execute() == []
