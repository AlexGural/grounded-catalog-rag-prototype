from collections.abc import AsyncIterator, Sequence
from typing import final

from app.application.conversation_resolution import resolve_snapshot
from app.application.dto.hotel_package_summary_dto import HotelPackageSummaryDTO
from app.application.dto.stream_chunk import StreamChunk
from app.application.reply_recording import stream_and_record
from app.application.stream_mapping import (
    hotel_packages_chunk,
    results_chunk,
    to_hotel_package_summaries,
)
from app.domain.entities.experience import Experience
from app.domain.entities.hotel import Hotel
from app.domain.entities.hotel_addon import HotelAddon
from app.domain.repositories.addon_repository import AddonRepository
from app.domain.repositories.conversation_repository import ConversationRepository
from app.domain.repositories.experience_repository import ExperienceRepository
from app.domain.repositories.hotel_repository import HotelRepository
from app.domain.services.embedding_interface import EmbeddingInterface
from app.domain.services.generation_interface import GenerationInterface
from app.domain.services.structured_extraction_interface import StructuredExtractionInterface
from app.domain.value_objects.conversation_snapshot import ConversationSnapshot
from app.domain.value_objects.coordinates import Coordinates


@final
class SearchExperiencesUseCase:
    def __init__(
        self,
        experience_repository: ExperienceRepository,
        hotel_repository: HotelRepository,
        addon_repository: AddonRepository,
        conversation_repository: ConversationRepository,
        embedding_service: EmbeddingInterface,
        extraction_service: StructuredExtractionInterface,
        generation_service: GenerationInterface,
        search_result_limit: int,
        nearby_hotel_limit: int,
        addons_per_nearby_hotel: int,
        conversation_history_turns: int,
    ) -> None:
        self._experience_repository = experience_repository
        self._hotel_repository = hotel_repository
        self._addon_repository = addon_repository
        self._conversation_repository = conversation_repository
        self._embedding_service = embedding_service
        self._extraction_service = extraction_service
        self._generation_service = generation_service
        self._search_result_limit = search_result_limit
        self._nearby_hotel_limit = nearby_hotel_limit
        self._addons_per_nearby_hotel = addons_per_nearby_hotel
        self._conversation_history_turns = conversation_history_turns

    async def execute(self, *, session_id: str, message: str) -> AsyncIterator[StreamChunk]:
        yield StreamChunk.session(session_id)

        snapshot = await resolve_snapshot(
            conversation_repository=self._conversation_repository,
            extraction_service=self._extraction_service,
            session_id=session_id,
            message=message,
        )
        if snapshot is None:
            yield StreamChunk.error("Couldn't understand that request — could you rephrase it?")
            return
        await self._conversation_repository.save(snapshot)

        if not snapshot.known_filters():
            yield StreamChunk.error("Tell me what kind of experience you're looking for.")
            return

        embedding = await self._embedding_service.embed(snapshot.effective_query(message))
        experiences = await self._search(snapshot, embedding)
        yield results_chunk(experiences, snapshot)

        if not experiences:
            nearby_hotels = await self._hotels_without_an_experience(
                snapshot.reference_coordinates, embedding
            )
            nearby_hotel_addons = await self._addons_for(nearby_hotels, embedding)
            yield hotel_packages_chunk(
                to_hotel_package_summaries(nearby_hotels, nearby_hotel_addons, experience_id=None)
            )

            tokens = self._generation_service.stream_no_results_guidance(
                user_message=message,
                snapshot=snapshot,
                nearby_hotels=nearby_hotels,
                nearby_hotel_addons=nearby_hotel_addons,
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

        # Anchored per experience, not just the top result — a wide radius needs every
        # hotel correct. Add-ons for all of them are fetched in a single batched query.
        hotels_by_reference = await self._hotels_by_reference(experiences)
        every_nearby_hotel = [h for hotels in hotels_by_reference.values() for h in hotels]
        every_nearby_addon = await self._addons_for(every_nearby_hotel, embedding)

        all_packages: list[HotelPackageSummaryDTO] = []
        for experience in experiences:
            all_packages.extend(
                to_hotel_package_summaries(
                    hotels_by_reference[experience.coordinates],
                    every_nearby_addon,
                    experience_id=experience.id,
                )
            )
        yield hotel_packages_chunk(all_packages)

        top_nearby_hotels = hotels_by_reference[experiences[0].coordinates]

        tokens = self._generation_service.stream_search_response(
            user_message=message,
            snapshot=snapshot,
            experiences=experiences,
            nearby_hotels=top_nearby_hotels,
            nearby_hotel_addons=_addons_of(top_nearby_hotels, every_nearby_addon),
        )
        async for chunk in stream_and_record(
            tokens,
            conversation_repository=self._conversation_repository,
            snapshot=snapshot,
            user_message=message,
            max_history_turns=self._conversation_history_turns,
        ):
            yield chunk

    async def _search(
        self, snapshot: ConversationSnapshot, semantic_embedding: list[float]
    ) -> list[Experience]:
        return await self._experience_repository.search(
            semantic_embedding=semantic_embedding,
            category=snapshot.category,
            location=snapshot.location,
            date_from=snapshot.date_from,
            date_to=snapshot.date_to,
            max_price=snapshot.max_price,
            reference_coordinates=snapshot.reference_coordinates,
            max_distance_km=snapshot.max_distance_km,
            has_semantic_intent=snapshot.has_semantic_intent,
            limit=self._search_result_limit,
        )

    async def _hotels_by_reference(
        self, experiences: Sequence[Experience]
    ) -> dict[Coordinates, list[Hotel]]:
        """A hotel's coordinates come from its city, so experiences sharing a city share
        their nearby hotels — one query per distinct point, not one per experience."""

        by_reference: dict[Coordinates, list[Hotel]] = {}

        for experience in experiences:
            if experience.coordinates not in by_reference:
                by_reference[experience.coordinates] = await self._hotel_repository.nearest_to(
                    reference=experience.coordinates,
                    limit=self._nearby_hotel_limit,
                )

        return by_reference

    async def _hotels_without_an_experience(
        self, reference: Coordinates | None, semantic_embedding: list[float]
    ) -> list[Hotel]:
        """No experience means no anchor from one. A resolved city still gives proximity;
        without even that, hotel embeddings are the only signal left — and a thematically
        close hotel beats a dead end."""

        if reference is not None:
            return await self._hotel_repository.nearest_to(
                reference=reference, limit=self._nearby_hotel_limit
            )

        return await self._hotel_repository.search_by_vibe(
            semantic_embedding=semantic_embedding,
            exclude_hotel_id=None,
            limit=self._nearby_hotel_limit,
        )

    async def _addons_for(
        self, hotels: Sequence[Hotel], semantic_embedding: list[float]
    ) -> list[HotelAddon]:
        return await self._addon_repository.search_for_hotels(
            hotel_ids=list(dict.fromkeys(hotel.id for hotel in hotels)),
            semantic_embedding=semantic_embedding,
            limit_per_hotel=self._addons_per_nearby_hotel,
        )


def _addons_of(hotels: Sequence[Hotel], addons: Sequence[HotelAddon]) -> list[HotelAddon]:
    hotel_ids = {hotel.id for hotel in hotels}

    return [addon for addon in addons if addon.hotel_id in hotel_ids]
