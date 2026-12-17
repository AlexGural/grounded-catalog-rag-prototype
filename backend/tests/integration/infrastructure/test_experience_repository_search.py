"""Runs against the dedicated `matching_test` database created and wiped by the
integration `conftest.py` (set TEST_DATABASE_URL to point elsewhere). Skips
itself if Postgres isn't reachable.

Test cases:
- A location with no explicit `max_distance_km` returns the N nearest
  matches ordered by real distance, not a hard radius cutoff.
- A location WITH an explicit `max_distance_km` still hard-excludes
  anything beyond it (existing radius-cutoff behavior is unchanged).
- With no explicit `max_distance_km` but `has_semantic_intent=True` (a real
  vibe/category/party-type behind the query), ranking follows relevance
  instead of raw geo distance.
- With `has_semantic_intent=False` (a bare "what's near me" ask), ranking
  still follows raw geo distance — the original fallback behavior.
"""

from collections.abc import AsyncIterator
from datetime import date
from decimal import Decimal

import pytest
import pytest_asyncio
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.domain.value_objects.coordinates import Coordinates
from app.infrastructure.db.models.city_model import CityModel
from app.infrastructure.db.models.experience_model import ExperienceModel
from app.infrastructure.db.repositories.sqlalchemy_experience_repository import (
    SqlAlchemyExperienceRepository,
)

_UNIT_EMBEDDING = [1.0] + [0.0] * 383
# Dortmund's real coordinates — cities planted below sit at increasing
# distances from here (~0km, ~20km, ~60km, ~500km) to exercise ordering.
_REFERENCE = Coordinates(latitude=51.5136, longitude=7.4653)

_QUERY_EMBEDDING = _UNIT_EMBEDDING
_SEMANTIC_MATCH_EMBEDDING = _UNIT_EMBEDDING  # cosine distance 0 to the query
_PARTIAL_MATCH_EMBEDDING = [0.7, (1 - 0.7**2) ** 0.5] + [0.0] * 382  # cosine distance 0.3


@pytest_asyncio.fixture
async def planted_experiences(
    session: AsyncSession,
) -> AsyncIterator[list[tuple[int, int]]]:
    """Four (city, experience) pairs at ~0km, ~20km, ~60km, ~500km from
    `_REFERENCE`, all topically identical (same unit embedding) so only
    distance decides ordering/inclusion.
    """
    layout = [
        ("Test City At Reference", 51.5136, 7.4653),
        ("Test City 20km Away", 51.4818, 7.2162),
        ("Test City 60km Away", 52.0541, 7.4653),
        ("Test City 500km Away", 48.1351, 11.5820),
    ]
    planted: list[tuple[int, int]] = []
    for name, lat, lon in layout:
        city = CityModel(name=name, latitude=lat, longitude=lon)
        session.add(city)
        await session.flush()
        experience = ExperienceModel(
            title=f"Canary at {name}",
            category="zoo",
            city_id=city.id,
            venue="Test Venue",
            date_from=date(2026, 1, 1),
            date_to=date(2026, 12, 31),
            description="",
            price_from=Decimal("10.00"),
            embedding=_UNIT_EMBEDDING,
        )
        session.add(experience)
        await session.flush()
        planted.append((city.id, experience.id))
    await session.commit()

    yield planted

    for city_id, experience_id in planted:
        await session.execute(text("DELETE FROM experiences WHERE id = :id"), {"id": experience_id})
        await session.execute(text("DELETE FROM cities WHERE id = :id"), {"id": city_id})
    await session.commit()


@pytest.mark.asyncio
async def test_no_distance_given_returns_nearest_three_ordered_by_distance(
    session_factory: async_sessionmaker[AsyncSession],
    planted_experiences: list[tuple[int, int]],
) -> None:
    repository = SqlAlchemyExperienceRepository(
        session_factory,
        semantic_distance_threshold=0.55,
        nearest_fallback_limit=3,
        nearest_fallback_max_km=150.0,
    )
    planted_experience_ids = {experience_id for _, experience_id in planted_experiences}

    results = await repository.search(
        semantic_embedding=_UNIT_EMBEDDING,
        category=None,
        location="ignored — coordinates already resolved",
        date_from=None,
        date_to=None,
        max_price=None,
        reference_coordinates=_REFERENCE,
        max_distance_km=None,
        has_semantic_intent=False,
        limit=8,
    )
    planted_results = [r for r in results if r.id in planted_experience_ids]

    assert len(planted_results) == 3
    distances = [r.coordinates.distance_km(_REFERENCE) for r in planted_results]
    assert distances == sorted(distances)
    assert distances[-1] < 100  # the ~500km-away canary must be excluded


@pytest.mark.asyncio
async def test_no_distance_given_never_surfaces_something_absurdly_far(
    session: AsyncSession, session_factory: async_sessionmaker[AsyncSession]
) -> None:
    """Regression test: with a sparse catalog, "nearest N" with no ceiling
    could return the closest match that exists even if it's hundreds of km
    away (e.g. "near Dortmund" surfacing a Prague city break) — that reads
    as broken, not "closest available", to anyone watching a demo.
    """
    city = CityModel(name="Test City Far Away", latitude=48.1351, longitude=11.5820)  # ~478km
    session.add(city)
    await session.flush()
    experience = ExperienceModel(
        title="Lone Distant Canary",
        category="zoo",
        city_id=city.id,
        venue="Test Venue",
        date_from=date(2026, 1, 1),
        date_to=date(2026, 12, 31),
        description="",
        price_from=Decimal("10.00"),
        embedding=_UNIT_EMBEDDING,
    )
    session.add(experience)
    await session.commit()
    experience_id = experience.id
    city_id = city.id

    try:
        repository = SqlAlchemyExperienceRepository(
            session_factory,
            semantic_distance_threshold=0.55,
            nearest_fallback_limit=3,
            nearest_fallback_max_km=150.0,
        )
        results = await repository.search(
            semantic_embedding=_UNIT_EMBEDDING,
            category=None,
            location="ignored — coordinates already resolved",
            date_from=None,
            date_to=None,
            max_price=None,
            reference_coordinates=_REFERENCE,
            max_distance_km=None,
            has_semantic_intent=False,
            limit=8,
        )
        assert experience_id not in {r.id for r in results}
    finally:
        await session.execute(text("DELETE FROM experiences WHERE id = :id"), {"id": experience_id})
        await session.execute(text("DELETE FROM cities WHERE id = :id"), {"id": city_id})
        await session.commit()


@pytest.mark.asyncio
async def test_explicit_distance_still_hard_excludes_beyond_it(
    session_factory: async_sessionmaker[AsyncSession],
    planted_experiences: list[tuple[int, int]],
) -> None:
    repository = SqlAlchemyExperienceRepository(
        session_factory,
        semantic_distance_threshold=0.55,
        nearest_fallback_limit=3,
        nearest_fallback_max_km=150.0,
    )
    planted_experience_ids = {experience_id for _, experience_id in planted_experiences}

    results = await repository.search(
        semantic_embedding=_UNIT_EMBEDDING,
        category=None,
        location="ignored — coordinates already resolved",
        date_from=None,
        date_to=None,
        max_price=None,
        reference_coordinates=_REFERENCE,
        max_distance_km=30.0,
        has_semantic_intent=False,
        limit=8,
    )
    planted_results = [r for r in results if r.id in planted_experience_ids]

    # Only the ~0km and ~20km canaries are within 30km; ~60km and ~500km
    # must be excluded even though "nearest 3" would otherwise include ~60km.
    assert len(planted_results) == 2
    assert all(r.coordinates.distance_km(_REFERENCE) <= 30.0 for r in planted_results)


@pytest_asyncio.fixture
async def semantic_vs_geo_experiences(session: AsyncSession) -> AsyncIterator[dict[str, int]]:
    """A closer-but-weaker semantic match (~20km, cosine distance 0.3) and a
    farther-but-perfect semantic match (~60km, cosine distance 0) — isolates
    whether ranking follows geography or relevance.
    """
    layout = [
        ("geo_near", "Test City 20km Away Semantic", 51.4818, 7.2162, _PARTIAL_MATCH_EMBEDDING),
        (
            "semantic_near",
            "Test City 60km Away Semantic",
            52.0541,
            7.4653,
            _SEMANTIC_MATCH_EMBEDDING,
        ),
    ]
    ids: dict[str, int] = {}
    planted: list[tuple[int, int]] = []
    for key, name, lat, lon, embedding in layout:
        city = CityModel(name=name, latitude=lat, longitude=lon)
        session.add(city)
        await session.flush()
        experience = ExperienceModel(
            title=f"Canary {key}",
            category="zoo",
            city_id=city.id,
            venue="Test Venue",
            date_from=date(2026, 1, 1),
            date_to=date(2026, 12, 31),
            description="",
            price_from=Decimal("10.00"),
            embedding=embedding,
        )
        session.add(experience)
        await session.flush()
        ids[key] = experience.id
        planted.append((city.id, experience.id))
    await session.commit()

    yield ids

    for city_id, experience_id in planted:
        await session.execute(text("DELETE FROM experiences WHERE id = :id"), {"id": experience_id})
        await session.execute(text("DELETE FROM cities WHERE id = :id"), {"id": city_id})
    await session.commit()


@pytest.mark.asyncio
async def test_semantic_intent_ranks_by_relevance_not_geo_distance(
    session_factory: async_sessionmaker[AsyncSession],
    semantic_vs_geo_experiences: dict[str, int],
) -> None:
    repository = SqlAlchemyExperienceRepository(
        session_factory,
        semantic_distance_threshold=0.55,
        nearest_fallback_limit=3,
        nearest_fallback_max_km=150.0,
    )

    results = await repository.search(
        semantic_embedding=_QUERY_EMBEDDING,
        category=None,
        location="ignored — coordinates already resolved",
        date_from=None,
        date_to=None,
        max_price=None,
        reference_coordinates=_REFERENCE,
        max_distance_km=None,
        has_semantic_intent=True,
        limit=8,
    )
    ranked_ids = [r.id for r in results if r.id in semantic_vs_geo_experiences.values()]

    assert ranked_ids == [
        semantic_vs_geo_experiences["semantic_near"],
        semantic_vs_geo_experiences["geo_near"],
    ]


@pytest.mark.asyncio
async def test_no_semantic_intent_still_ranks_by_geo_distance(
    session_factory: async_sessionmaker[AsyncSession],
    semantic_vs_geo_experiences: dict[str, int],
) -> None:
    repository = SqlAlchemyExperienceRepository(
        session_factory,
        semantic_distance_threshold=0.55,
        nearest_fallback_limit=3,
        nearest_fallback_max_km=150.0,
    )

    results = await repository.search(
        semantic_embedding=_QUERY_EMBEDDING,
        category=None,
        location="ignored — coordinates already resolved",
        date_from=None,
        date_to=None,
        max_price=None,
        reference_coordinates=_REFERENCE,
        max_distance_km=None,
        has_semantic_intent=False,
        limit=8,
    )
    ranked_ids = [r.id for r in results if r.id in semantic_vs_geo_experiences.values()]

    assert ranked_ids == [
        semantic_vs_geo_experiences["geo_near"],
        semantic_vs_geo_experiences["semantic_near"],
    ]
