from collections.abc import AsyncIterator
from uuid import uuid4

from dependency_injector.wiring import Provide, inject
from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from app.application.use_cases.search_experiences_use_case import SearchExperiencesUseCase
from app.infrastructure.di.containers import Container
from app.presentation.api.schemas.search_experiences_request import SearchExperiencesRequest
from app.presentation.api.streaming import format_sse

router = APIRouter()


@router.post("/search-experiences")
@inject
async def search_experiences(
    request: SearchExperiencesRequest,
    use_case: SearchExperiencesUseCase = Depends(Provide[Container.search_experiences_use_case]),
) -> StreamingResponse:
    session_id = request.session_id or str(uuid4())

    async def event_stream() -> AsyncIterator[str]:
        async for chunk in use_case.execute(session_id=session_id, message=request.message):
            yield format_sse(chunk)

    return StreamingResponse(event_stream(), media_type="text/event-stream")
