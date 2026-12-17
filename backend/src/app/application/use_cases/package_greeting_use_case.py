from collections.abc import AsyncIterator
from typing import final
from uuid import uuid4

from app.application.dto.stream_chunk import StreamChunk, stream_tokens_safely
from app.application.stream_mapping import addons_chunk
from app.domain.repositories.addon_repository import AddonRepository
from app.domain.repositories.hotel_repository import HotelRepository
from app.domain.services.generation_interface import GenerationInterface


@final
class PackageGreetingUseCase:
    def __init__(
        self,
        hotel_repository: HotelRepository,
        addon_repository: AddonRepository,
        generation_service: GenerationInterface,
        greeting_addon_count: int,
    ) -> None:
        self._hotel_repository = hotel_repository
        self._addon_repository = addon_repository
        self._generation_service = generation_service
        self._greeting_addon_count = greeting_addon_count

    async def execute(self, *, hotel_id: int) -> AsyncIterator[StreamChunk]:
        hotel = await self._hotel_repository.get_by_id(hotel_id)
        if hotel is None:
            yield StreamChunk.error(f"Hotel {hotel_id} was not found.")
            return

        yield StreamChunk.session(str(uuid4()))

        addons = await self._addon_repository.top_for_hotel(
            hotel_id=hotel_id, limit=self._greeting_addon_count
        )
        yield addons_chunk(addons)

        if not addons:
            yield StreamChunk.done()
            return

        tokens = self._generation_service.stream_greeting(hotel=hotel, addons=addons)
        async for chunk in stream_tokens_safely(tokens):
            yield chunk
