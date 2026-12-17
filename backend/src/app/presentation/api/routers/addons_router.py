from collections.abc import AsyncIterator
from uuid import uuid4

from dependency_injector.wiring import Provide, inject
from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from app.application.use_cases.recommend_addons_use_case import RecommendAddonsUseCase
from app.infrastructure.di.containers import Container
from app.presentation.api.schemas.recommend_addons_request import RecommendAddonsRequest
from app.presentation.api.streaming import format_sse

router = APIRouter()


@router.post("/recommend-addons/{hotel_id}")
@inject
async def recommend_addons(
    hotel_id: int,
    request: RecommendAddonsRequest,
    use_case: RecommendAddonsUseCase = Depends(Provide[Container.recommend_addons_use_case]),
) -> StreamingResponse:
    session_id = request.session_id or str(uuid4())

    async def event_stream() -> AsyncIterator[str]:
        async for chunk in use_case.execute(
            session_id=session_id, hotel_id=hotel_id, message=request.message
        ):
            yield format_sse(chunk)

    return StreamingResponse(event_stream(), media_type="text/event-stream")
