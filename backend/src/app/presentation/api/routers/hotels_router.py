from dependency_injector.wiring import Provide, inject
from fastapi import APIRouter, Depends

from app.application.dto.hotel_summary_dto import HotelSummaryDTO
from app.application.use_cases.list_hotels_use_case import ListHotelsUseCase
from app.infrastructure.di.containers import Container

router = APIRouter()


@router.get("/hotels")
@inject
async def list_hotels(
    use_case: ListHotelsUseCase = Depends(Provide[Container.list_hotels_use_case]),
) -> list[HotelSummaryDTO]:
    return await use_case.execute()
