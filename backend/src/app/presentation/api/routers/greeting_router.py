from collections.abc import AsyncIterator

from dependency_injector.wiring import Provide, inject
from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from app.application.use_cases.package_greeting_use_case import PackageGreetingUseCase
from app.infrastructure.di.containers import Container
from app.presentation.api.streaming import format_sse

router = APIRouter()


@router.get("/package-page-greeting/{hotel_id}")
@inject
async def package_page_greeting(
    hotel_id: int,
    use_case: PackageGreetingUseCase = Depends(Provide[Container.package_greeting_use_case]),
) -> StreamingResponse:
    async def event_stream() -> AsyncIterator[str]:
        async for chunk in use_case.execute(hotel_id=hotel_id):
            yield format_sse(chunk)

    return StreamingResponse(event_stream(), media_type="text/event-stream")
