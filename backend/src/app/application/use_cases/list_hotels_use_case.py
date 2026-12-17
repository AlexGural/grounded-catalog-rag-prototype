from typing import final

from app.application.dto.hotel_summary_dto import HotelSummaryDTO
from app.domain.repositories.hotel_repository import HotelRepository


@final
class ListHotelsUseCase:
    def __init__(self, hotel_repository: HotelRepository) -> None:
        self._hotel_repository = hotel_repository

    async def execute(self) -> list[HotelSummaryDTO]:
        hotels = await self._hotel_repository.list_all()
        return [HotelSummaryDTO(id=h.id, name=h.name, city=h.city) for h in hotels]
