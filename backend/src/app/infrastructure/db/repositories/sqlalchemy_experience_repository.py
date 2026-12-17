from datetime import date
from typing import final

from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.domain.entities.experience import Experience
from app.domain.repositories.experience_repository import ExperienceRepository
from app.domain.value_objects.category import Category
from app.domain.value_objects.coordinates import Coordinates
from app.domain.value_objects.date_range import DateRange
from app.domain.value_objects.price import Price
from app.infrastructure.db.haversine import haversine_km
from app.infrastructure.db.models.city_model import CityModel
from app.infrastructure.db.models.experience_model import ExperienceModel


@final
class SqlAlchemyExperienceRepository(ExperienceRepository):
    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        semantic_distance_threshold: float,
        nearest_fallback_limit: int,
        nearest_fallback_max_km: float,
    ) -> None:
        self._session_factory = session_factory
        # Cosine distance cutoff for "unrelated" — chosen by the sweep in `evals/run_retrieval.py`.
        self._max_semantic_distance = semantic_distance_threshold
        # "near <city>" with no number means "closest that exist" — capped at N, not a hard radius.
        self._nearest_fallback_limit = nearest_fallback_limit
        self._nearest_fallback_max_km = nearest_fallback_max_km

    async def search(
        self,
        *,
        semantic_embedding: list[float],
        category: Category | None,
        location: str | None,
        date_from: date | None,
        date_to: date | None,
        max_price: Price | None,
        reference_coordinates: Coordinates | None,
        max_distance_km: float | None,
        has_semantic_intent: bool,
        limit: int,
    ) -> list[Experience]:
        distance_expr = ExperienceModel.embedding.cosine_distance(semantic_embedding)
        conditions = [distance_expr <= self._max_semantic_distance]
        if category is not None:
            conditions.append(ExperienceModel.category == category.value)
        if location and reference_coordinates is None:
            # Unknown city (no coordinates) — fall back to a parametrized name match, not Haversine.
            conditions.append(CityModel.name.ilike(f"%{location}%"))
        if date_from is not None:
            conditions.append(ExperienceModel.date_to >= date_from)
        if date_to is not None:
            conditions.append(ExperienceModel.date_from <= date_to)
        if max_price is not None:
            conditions.append(ExperienceModel.price_from <= max_price.amount)

        order_by = distance_expr
        result_limit = limit
        if reference_coordinates is not None:
            geo_distance = haversine_km(reference_coordinates)
            if max_distance_km is not None:
                conditions.append(geo_distance <= max_distance_km)
            else:
                conditions.append(geo_distance <= self._nearest_fallback_max_km)
                result_limit = min(limit, self._nearest_fallback_limit)
                if not has_semantic_intent:
                    # A bare "what's near me" ask (no vibe/category/party-type) — rank by distance.
                    order_by = geo_distance

        stmt = (
            select(ExperienceModel, CityModel)
            .join(CityModel, ExperienceModel.city_id == CityModel.id)
            .where(and_(*conditions))
            .order_by(order_by)
            .limit(result_limit)
        )

        async with self._session_factory() as session:
            rows = (await session.execute(stmt)).all()
            return [_to_entity(experience, city) for experience, city in rows]


def _to_entity(experience: ExperienceModel, city: CityModel) -> Experience:
    return Experience(
        id=experience.id,
        title=experience.title,
        category=Category(experience.category),
        city=city.name,
        venue=experience.venue,
        date_range=DateRange(date_from=experience.date_from, date_to=experience.date_to),
        description=experience.description,
        price_from=Price(amount=experience.price_from, currency=experience.currency),
        coordinates=Coordinates(latitude=city.latitude, longitude=city.longitude),
    )
