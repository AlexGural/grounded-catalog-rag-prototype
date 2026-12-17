from collections.abc import AsyncIterator
from typing import final

from app.application.conversation_resolution import resolve_snapshot
from app.application.dto.stream_chunk import StreamChunk
from app.application.reply_recording import stream_and_record
from app.application.stream_mapping import addons_chunk
from app.domain.repositories.addon_repository import AddonRepository
from app.domain.repositories.conversation_repository import ConversationRepository
from app.domain.repositories.hotel_repository import HotelRepository
from app.domain.services.embedding_interface import EmbeddingInterface
from app.domain.services.generation_interface import GenerationInterface
from app.domain.services.structured_extraction_interface import StructuredExtractionInterface


@final
class RecommendAddonsUseCase:
    def __init__(
        self,
        hotel_repository: HotelRepository,
        addon_repository: AddonRepository,
        conversation_repository: ConversationRepository,
        embedding_service: EmbeddingInterface,
        extraction_service: StructuredExtractionInterface,
        generation_service: GenerationInterface,
        addon_recommendation_limit: int,
        addon_full_list_limit: int,
        alternative_hotel_limit: int,
        conversation_history_turns: int,
    ) -> None:
        self._hotel_repository = hotel_repository
        self._addon_repository = addon_repository
        self._conversation_repository = conversation_repository
        self._embedding_service = embedding_service
        self._extraction_service = extraction_service
        self._generation_service = generation_service
        self._addon_recommendation_limit = addon_recommendation_limit
        self._addon_full_list_limit = addon_full_list_limit
        self._alternative_hotel_limit = alternative_hotel_limit
        self._conversation_history_turns = conversation_history_turns

    async def execute(
        self,
        *,
        session_id: str,
        hotel_id: int,
        message: str,
    ) -> AsyncIterator[StreamChunk]:
        yield StreamChunk.session(session_id)

        hotel = await self._hotel_repository.get_by_id(hotel_id)

        if hotel is None:
            yield StreamChunk.error(f"Hotel {hotel_id} was not found.")

            return

        snapshot = await resolve_snapshot(
            conversation_repository=self._conversation_repository,
            extraction_service=self._extraction_service,
            session_id=session_id,
            message=message,
        )

        if snapshot is None:
            yield StreamChunk.error("Couldn't understand that — could you rephrase it?")

            return

        await self._conversation_repository.save(snapshot)

        embedding = await self._embedding_service.embed(snapshot.effective_query(message))
        if snapshot.known_filters():
            addons = await self._addon_repository.search_for_hotel(
                hotel_id=hotel_id,
                semantic_embedding=embedding,
                limit=self._addon_recommendation_limit,
            )
        else:
            # Nothing specific known yet — show the real full list, not a narrow semantic guess.
            addons = await self._addon_repository.top_for_hotel(
                hotel_id=hotel_id, limit=self._addon_full_list_limit
            )
        yield addons_chunk(addons)

        if not addons:
            tokens = self._generation_service.stream_no_results_guidance(
                user_message=message, snapshot=snapshot
            )
            async for chunk in stream_and_record(
                tokens,
                conversation_repository=self._conversation_repository,
                snapshot=snapshot,
                user_message=message,
                max_history_turns=self._conversation_history_turns,
            ):
                yield chunk

            return

        # Reuses the embedding so a mismatch can suggest switching hotels, not force-fit this one.
        alternative_hotels = await self._hotel_repository.search_by_vibe(
            semantic_embedding=embedding,
            exclude_hotel_id=hotel_id,
            limit=self._alternative_hotel_limit,
        )

        tokens = self._generation_service.stream_addon_recommendation(
            user_message=message,
            snapshot=snapshot,
            hotel=hotel,
            addons=addons,
            alternative_hotels=alternative_hotels,
        )
        async for chunk in stream_and_record(
            tokens,
            conversation_repository=self._conversation_repository,
            snapshot=snapshot,
            user_message=message,
            max_history_turns=self._conversation_history_turns,
        ):
            yield chunk
