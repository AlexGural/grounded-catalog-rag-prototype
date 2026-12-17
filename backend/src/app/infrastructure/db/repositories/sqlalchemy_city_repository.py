from typing import final

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.domain.entities.city import City
from app.domain.repositories.city_repository import CityRepository
from app.domain.value_objects.coordinates import Coordinates
from app.infrastructure.db.models.city_model import CityModel


@final
class SqlAlchemyCityRepository(CityRepository):
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def find_by_name(self, name: str) -> City | None:
        stmt = select(CityModel).where(func.lower(CityModel.name) == name.strip().lower())
        async with self._session_factory() as session:
            model = (await session.execute(stmt)).scalar_one_or_none()
        if model is None:
            return None
        return City(
            id=model.id,
            name=model.name,
            coordinates=Coordinates(latitude=model.latitude, longitude=model.longitude),
        )
