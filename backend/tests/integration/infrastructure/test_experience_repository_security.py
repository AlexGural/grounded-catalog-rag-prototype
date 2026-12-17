"""Runs against the dedicated `matching_test` database created and wiped by the
integration `conftest.py` (set TEST_DATABASE_URL to point elsewhere). Skips
itself if Postgres isn't reachable.

Infrastructure-level on purpose: SQL-injection safety is a property of the
real query builder + driver, so a fake repository couldn't prove it.
"""

from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.infrastructure.db.models.city_model import CityModel
from app.infrastructure.db.models.experience_model import ExperienceModel
from app.infrastructure.db.repositories.sqlalchemy_experience_repository import (
    SqlAlchemyExperienceRepository,
)

_INJECTION_PAYLOAD = "'; DROP TABLE experiences; --"
# A degenerate all-zero vector has undefined (NaN) cosine distance to
# anything, including itself — always failing the repository's similarity
# threshold. A unit vector keeps the math well-defined for these tests.
_UNIT_EMBEDDING = [1.0] + [0.0] * 383


@pytest.mark.asyncio
async def test_injection_shaped_location_does_not_execute_as_sql(
    session: AsyncSession, session_factory: async_sessionmaker[AsyncSession]
) -> None:
    before_count = (await session.execute(text("SELECT count(*) FROM experiences"))).scalar_one()

    repository = SqlAlchemyExperienceRepository(
        session_factory,
        semantic_distance_threshold=0.55,
        nearest_fallback_limit=3,
        nearest_fallback_max_km=150.0,
    )

    # Should raise nothing — `location` is bound as a parameter, not
    # concatenated into the query text.
    results = await repository.search(
        semantic_embedding=_UNIT_EMBEDDING,
        category=None,
        location=_INJECTION_PAYLOAD,
        date_from=None,
        date_to=None,
        max_price=None,
        reference_coordinates=None,
        max_distance_km=None,
        has_semantic_intent=False,
        limit=5,
    )

    # No real city matches the payload literally, so it's a legitimate
    # empty result — not an error, not a bypassed filter.
    assert results == []

    after_count = (await session.execute(text("SELECT count(*) FROM experiences"))).scalar_one()
    assert after_count == before_count


@pytest.mark.asyncio
async def test_injection_payload_is_stored_and_matched_only_as_literal_text(
    session: AsyncSession, session_factory: async_sessionmaker[AsyncSession]
) -> None:
    """A row whose *real* city name happens to equal the payload string
    should still be matched normally — proving the value is treated as
    literal data both going in and coming out, not as SQL in either
    direction.

    Committed (not just flushed) since the repository opens its own
    session/connection per call and wouldn't see an uncommitted row from a
    different one; cleaned up explicitly afterward.
    """
    planted_city = CityModel(name=_INJECTION_PAYLOAD, latitude=0.0, longitude=0.0)
    session.add(planted_city)
    await session.flush()

    planted_experience = ExperienceModel(
        title="Injection Canary",
        category="zoo",
        city_id=planted_city.id,
        venue="Test Venue",
        date_from=date(2026, 1, 1),
        date_to=date(2026, 12, 31),
        description="",
        price_from=Decimal("10.00"),
        embedding=_UNIT_EMBEDDING,
    )
    session.add(planted_experience)
    await session.commit()
    planted_experience_id = planted_experience.id
    planted_city_id = planted_city.id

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
            location=_INJECTION_PAYLOAD,
            date_from=None,
            date_to=None,
            max_price=None,
            reference_coordinates=None,
            max_distance_km=None,
            has_semantic_intent=False,
            limit=5,
        )
        assert any(r.id == planted_experience_id for r in results)
    finally:
        await session.execute(
            text("DELETE FROM experiences WHERE id = :id"), {"id": planted_experience_id}
        )
        await session.execute(text("DELETE FROM cities WHERE id = :id"), {"id": planted_city_id})
        await session.commit()
