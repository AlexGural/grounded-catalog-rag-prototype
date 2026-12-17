from collections.abc import Sequence
from typing import final

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import aliased

from app.domain.entities.hotel_addon import HotelAddon
from app.domain.repositories.addon_repository import AddonRepository
from app.domain.value_objects.price import Price
from app.infrastructure.db.models.hotel_addon_model import HotelAddonModel


@final
class SqlAlchemyAddonRepository(AddonRepository):
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def search_for_hotel(
        self, *, hotel_id: int, semantic_embedding: list[float], limit: int
    ) -> list[HotelAddon]:
        stmt = (
            select(HotelAddonModel)
            .where(HotelAddonModel.hotel_id == hotel_id)
            .order_by(HotelAddonModel.embedding.cosine_distance(semantic_embedding))
            .limit(limit)
        )
        async with self._session_factory() as session:
            result = await session.execute(stmt)
            return [_to_entity(row) for row in result.scalars().all()]

    async def search_for_hotels(
        self,
        *,
        hotel_ids: Sequence[int],
        semantic_embedding: list[float],
        limit_per_hotel: int,
    ) -> list[HotelAddon]:
        """One query for every hotel: ranks each hotel's add-ons independently with a
        window function, then keeps the top `limit_per_hotel` per partition. Replaces
        a per-hotel query loop, so cost no longer grows with the number of hotels."""

        if not hotel_ids:
            return []

        rank = (
            func.row_number()
            .over(
                partition_by=HotelAddonModel.hotel_id,
                order_by=HotelAddonModel.embedding.cosine_distance(semantic_embedding),
            )
            .label("addon_rank")
        )
        ranked = (
            select(HotelAddonModel, rank).where(HotelAddonModel.hotel_id.in_(hotel_ids)).subquery()
        )
        ranked_addon = aliased(HotelAddonModel, ranked)
        stmt = (
            select(ranked_addon)
            .where(ranked.c.addon_rank <= limit_per_hotel)
            .order_by(ranked.c.hotel_id, ranked.c.addon_rank)
        )

        async with self._session_factory() as session:
            result = await session.execute(stmt)
            return [_to_entity(row) for row in result.scalars().all()]

    async def top_for_hotel(self, *, hotel_id: int, limit: int) -> list[HotelAddon]:
        stmt = (
            select(HotelAddonModel)
            .where(HotelAddonModel.hotel_id == hotel_id)
            .order_by(HotelAddonModel.price.desc())
            .limit(limit)
        )
        async with self._session_factory() as session:
            result = await session.execute(stmt)
            return [_to_entity(row) for row in result.scalars().all()]


def _to_entity(model: HotelAddonModel) -> HotelAddon:
    return HotelAddon(
        id=model.id,
        hotel_id=model.hotel_id,
        name=model.name,
        description=model.description,
        price=Price(amount=model.price, currency=model.currency),
    )
