from typing import final

from sqlalchemy import Row, Select, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.domain.entities.hotel import Hotel
from app.domain.repositories.hotel_repository import HotelRepository
from app.domain.value_objects.coordinates import Coordinates
from app.infrastructure.db.haversine import haversine_km
from app.infrastructure.db.models.city_model import CityModel
from app.infrastructure.db.models.hotel_model import HotelModel

# Explicit projection, not `select(HotelModel, CityModel)`: the ORM entities would
# drag `embedding vector(384)` into every row, and no read path here needs it.
type _HotelRow = Row[tuple[int, str, str, str, float, float]]


@final
class SqlAlchemyHotelRepository(HotelRepository):
    def __init__(
        self, session_factory: async_sessionmaker[AsyncSession], semantic_distance_threshold: float
    ) -> None:
        self._session_factory = session_factory
        # Shares the cutoff with `SqlAlchemyExperienceRepository` — not calibrated for hotels.
        self._max_semantic_distance = semantic_distance_threshold

    async def get_by_id(self, hotel_id: int) -> Hotel | None:
        stmt = self._select_with_city().where(HotelModel.id == hotel_id)
        async with self._session_factory() as session:
            row = (await session.execute(stmt)).first()
        return _to_entity(row) if row is not None else None

    async def list_all(self) -> list[Hotel]:
        stmt = self._select_with_city().order_by(HotelModel.name)
        async with self._session_factory() as session:
            rows = (await session.execute(stmt)).all()
        return [_to_entity(row) for row in rows]

    async def nearest_to(self, *, reference: Coordinates, limit: int) -> list[Hotel]:
        """Orders by real distance in SQL and cuts to `limit` there — the catalogue
        never reaches Python, however large it gets."""

        # Hotel coordinates come from the city, so same-city hotels are exactly
        # equidistant — `id` breaks those ties so the same query keeps returning
        # the same hotels instead of an arbitrary pick.
        stmt = (
            self._select_with_city().order_by(haversine_km(reference), HotelModel.id).limit(limit)
        )
        async with self._session_factory() as session:
            rows = (await session.execute(stmt)).all()
        return [_to_entity(row) for row in rows]

    async def search_by_vibe(
        self, *, semantic_embedding: list[float], exclude_hotel_id: int | None, limit: int
    ) -> list[Hotel]:
        """Matches a free-text vibe against hotel embeddings to suggest a different hotel."""
        distance_expr = HotelModel.embedding.cosine_distance(semantic_embedding)
        conditions = [distance_expr <= self._max_semantic_distance]
        if exclude_hotel_id is not None:
            conditions.append(HotelModel.id != exclude_hotel_id)

        stmt = self._select_with_city().where(*conditions).order_by(distance_expr).limit(limit)
        async with self._session_factory() as session:
            rows = (await session.execute(stmt)).all()
        return [_to_entity(row) for row in rows]

    @staticmethod
    def _select_with_city() -> Select[tuple[int, str, str, str, float, float]]:
        return select(
            HotelModel.id,
            HotelModel.name,
            HotelModel.description,
            CityModel.name.label("city_name"),
            CityModel.latitude,
            CityModel.longitude,
        ).join(CityModel, HotelModel.city_id == CityModel.id)


def _to_entity(row: _HotelRow) -> Hotel:
    hotel_id, name, description, city_name, latitude, longitude = row

    return Hotel(
        id=hotel_id,
        name=name,
        city=city_name,
        coordinates=Coordinates(latitude=latitude, longitude=longitude),
        description=description,
    )
