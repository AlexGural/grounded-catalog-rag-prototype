import json
from decimal import Decimal

import pytest
from tests.unit.application.fakes import (
    FakeAddonRepository,
    FakeGenerationService,
    FakeHotelRepository,
)

from app.application.dto.stream_chunk import StreamChunk
from app.application.use_cases.package_greeting_use_case import PackageGreetingUseCase
from app.domain.entities.hotel import Hotel
from app.domain.entities.hotel_addon import HotelAddon
from app.domain.value_objects.coordinates import Coordinates
from app.domain.value_objects.price import Price

_HOTEL = Hotel(
    id=1,
    name="Rust Family Resort",
    city="Rust",
    coordinates=Coordinates(48.2667, 7.7217),
    description="",
)
_ADDON = HotelAddon(
    id=1,
    hotel_id=1,
    name="Couples Spa Evening",
    description="Romantic spa for two.",
    price=Price(amount=Decimal("89.00")),
)


async def _collect(use_case: PackageGreetingUseCase, hotel_id: int) -> list[StreamChunk]:
    return [chunk async for chunk in use_case.execute(hotel_id=hotel_id)]


@pytest.mark.asyncio
async def test_unknown_hotel_yields_error_only() -> None:
    use_case = PackageGreetingUseCase(
        hotel_repository=FakeHotelRepository({}),
        addon_repository=FakeAddonRepository(),
        generation_service=FakeGenerationService(),
        greeting_addon_count=3,
    )

    chunks = await _collect(use_case, hotel_id=999)

    assert [c.event for c in chunks] == ["error"]


@pytest.mark.asyncio
async def test_no_addons_skips_generation() -> None:
    generation_service = FakeGenerationService()
    use_case = PackageGreetingUseCase(
        hotel_repository=FakeHotelRepository({1: _HOTEL}),
        addon_repository=FakeAddonRepository(top_results=[]),
        generation_service=generation_service,
        greeting_addon_count=3,
    )

    chunks = await _collect(use_case, hotel_id=1)

    assert [c.event for c in chunks] == ["session", "addons", "done"]
    assert generation_service.greeting_calls == []


@pytest.mark.asyncio
async def test_happy_path_streams_addons_then_greeting() -> None:
    generation_service = FakeGenerationService(tokens=["Welcome", " back!"])
    use_case = PackageGreetingUseCase(
        hotel_repository=FakeHotelRepository({1: _HOTEL}),
        addon_repository=FakeAddonRepository(top_results=[_ADDON]),
        generation_service=generation_service,
        greeting_addon_count=3,
    )

    chunks = await _collect(use_case, hotel_id=1)

    assert [c.event for c in chunks] == ["session", "addons", "token", "token", "done"]
    addons = json.loads(chunks[1].data)
    assert addons[0]["name"] == "Couples Spa Evening"
    assert generation_service.greeting_calls[0]["hotel"] == _HOTEL


@pytest.mark.asyncio
async def test_each_call_gets_a_fresh_session_id() -> None:
    use_case = PackageGreetingUseCase(
        hotel_repository=FakeHotelRepository({1: _HOTEL}),
        addon_repository=FakeAddonRepository(top_results=[_ADDON]),
        generation_service=FakeGenerationService(),
        greeting_addon_count=3,
    )

    first = await _collect(use_case, hotel_id=1)
    second = await _collect(use_case, hotel_id=1)

    first_session = json.loads(first[0].data)["session_id"]
    second_session = json.loads(second[0].data)["session_id"]
    assert first_session != second_session
