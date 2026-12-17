"""Runs against the dedicated `matching_test` database created by the integration
`conftest.py`, which also wipes it before each test — so these assertions can name
exact hotels instead of filtering their own rows out of seeded data.

Test cases:
- `nearest_to` orders hotels by real geographic distance, computed in SQL.
- `nearest_to` cuts to `limit` in SQL, so the catalogue never reaches Python.
- `search_for_hotels` applies `limit_per_hotel` *per hotel*, not across the whole
  result — the guarantee the window function exists for.
- `search_for_hotels` ranks each hotel's add-ons by semantic distance.
- `search_for_hotels` with no hotel ids short-circuits to an empty list.
"""

from decimal import Decimal

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.domain.value_objects.coordinates import Coordinates
from app.infrastructure.db.models.city_model import CityModel
from app.infrastructure.db.models.hotel_addon_model import HotelAddonModel
from app.infrastructure.db.models.hotel_model import HotelModel
from app.infrastructure.db.repositories.sqlalchemy_addon_repository import (
    SqlAlchemyAddonRepository,
)
from app.infrastructure.db.repositories.sqlalchemy_hotel_repository import (
    SqlAlchemyHotelRepository,
)

_UNIT_EMBEDDING = [1.0] + [0.0] * 383
_NEAR_MATCH_EMBEDDING = [0.7, (1 - 0.7**2) ** 0.5] + [0.0] * 382  # cosine distance 0.3
_FAR_MATCH_EMBEDDING = [0.0, 1.0] + [0.0] * 382  # cosine distance 1.0

# Dortmund — planted cities sit at increasing distances from here.
_REFERENCE = Coordinates(latitude=51.5136, longitude=7.4653)


@pytest_asyncio.fixture
async def planted_hotels(session: AsyncSession) -> list[int]:
    """Three hotels at ~0km, ~20km and ~500km from `_REFERENCE`, each with three
    add-ons at cosine distances 0.0, 0.3 and 1.0 from `_UNIT_EMBEDDING`.
    """
    layout = [
        ("Canary City At Reference", 51.5136, 7.4653),
        ("Canary City 20km Away", 51.4818, 7.2162),
        ("Canary City 500km Away", 48.1351, 11.5820),
    ]
    city_ids: list[int] = []
    hotel_ids: list[int] = []
    for name, latitude, longitude in layout:
        city = CityModel(name=name, latitude=latitude, longitude=longitude)
        session.add(city)
        await session.flush()
        city_ids.append(city.id)

        hotel = HotelModel(
            name=f"Canary Hotel at {name}",
            city_id=city.id,
            description="",
            embedding=_UNIT_EMBEDDING,
        )
        session.add(hotel)
        await session.flush()
        hotel_ids.append(hotel.id)

        for rank, embedding in enumerate(
            (_UNIT_EMBEDDING, _NEAR_MATCH_EMBEDDING, _FAR_MATCH_EMBEDDING)
        ):
            session.add(
                HotelAddonModel(
                    hotel_id=hotel.id,
                    name=f"Addon {rank} for hotel {hotel.id}",
                    description="",
                    price=Decimal("10.00"),
                    embedding=embedding,
                )
            )
    await session.commit()

    return hotel_ids


def _hotel_repository(
    session_factory: async_sessionmaker[AsyncSession],
) -> SqlAlchemyHotelRepository:
    return SqlAlchemyHotelRepository(session_factory, semantic_distance_threshold=0.55)


@pytest.mark.asyncio
async def test_nearest_to_orders_by_real_distance(
    session_factory: async_sessionmaker[AsyncSession],
    planted_hotels: list[int],
) -> None:
    results = await _hotel_repository(session_factory).nearest_to(reference=_REFERENCE, limit=500)

    assert [hotel.id for hotel in results] == planted_hotels  # planted nearest-first
    distances = [hotel.coordinates.distance_km(_REFERENCE) for hotel in results]
    assert distances == sorted(distances)


@pytest.mark.asyncio
async def test_nearest_to_cuts_to_the_limit_in_sql(
    session_factory: async_sessionmaker[AsyncSession],
    planted_hotels: list[int],
) -> None:
    top_two = await _hotel_repository(session_factory).nearest_to(reference=_REFERENCE, limit=2)

    # LIMIT must apply *after* ordering — the two nearest, not an arbitrary pair.
    assert [hotel.id for hotel in top_two] == planted_hotels[:2]


@pytest.mark.asyncio
async def test_nearest_to_is_deterministic_for_equidistant_hotels(
    session_factory: async_sessionmaker[AsyncSession],
    planted_hotels: list[int],
) -> None:
    """Hotels in the same city are exactly equidistant, so without a tiebreaker the
    same query could return a different pick each time.
    """
    repository = _hotel_repository(session_factory)

    first = await repository.nearest_to(reference=_REFERENCE, limit=5)
    second = await repository.nearest_to(reference=_REFERENCE, limit=5)

    assert [hotel.id for hotel in first] == [hotel.id for hotel in second]


@pytest.mark.asyncio
async def test_batched_addon_search_limits_per_hotel_not_overall(
    session_factory: async_sessionmaker[AsyncSession],
    planted_hotels: list[int],
) -> None:
    repository = SqlAlchemyAddonRepository(session_factory)

    addons = await repository.search_for_hotels(
        hotel_ids=planted_hotels,
        semantic_embedding=_UNIT_EMBEDDING,
        limit_per_hotel=2,
    )

    assert len(addons) == 2 * len(planted_hotels)
    per_hotel = {hotel_id: 0 for hotel_id in planted_hotels}
    for addon in addons:
        per_hotel[addon.hotel_id] += 1
    assert set(per_hotel.values()) == {2}


@pytest.mark.asyncio
async def test_batched_addon_search_ranks_each_hotel_by_semantic_distance(
    session_factory: async_sessionmaker[AsyncSession],
    planted_hotels: list[int],
) -> None:
    repository = SqlAlchemyAddonRepository(session_factory)

    addons = await repository.search_for_hotels(
        hotel_ids=planted_hotels,
        semantic_embedding=_UNIT_EMBEDDING,
        limit_per_hotel=2,
    )

    # Addon 0 (distance 0.0) and addon 1 (0.3) win; addon 2 (1.0) is dropped everywhere.
    assert all(not addon.name.startswith("Addon 2") for addon in addons)
    for hotel_id in planted_hotels:
        for_hotel = [addon.name for addon in addons if addon.hotel_id == hotel_id]
        assert for_hotel == [f"Addon 0 for hotel {hotel_id}", f"Addon 1 for hotel {hotel_id}"]


@pytest.mark.asyncio
async def test_batched_addon_search_short_circuits_on_no_hotels(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    repository = SqlAlchemyAddonRepository(session_factory)

    addons = await repository.search_for_hotels(
        hotel_ids=[],
        semantic_embedding=_UNIT_EMBEDDING,
        limit_per_hotel=2,
    )

    assert addons == []
