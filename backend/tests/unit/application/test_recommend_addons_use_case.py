from decimal import Decimal

import pytest
from tests.unit.application.fakes import (
    FakeAddonRepository,
    FakeConversationRepository,
    FakeEmbeddingService,
    FakeExtractionService,
    FakeGenerationService,
    FakeHotelRepository,
)

from app.application.dto.stream_chunk import StreamChunk
from app.application.use_cases.recommend_addons_use_case import RecommendAddonsUseCase
from app.domain.entities.hotel import Hotel
from app.domain.entities.hotel_addon import HotelAddon
from app.domain.value_objects.conversation_snapshot import ConversationSnapshot
from app.domain.value_objects.coordinates import Coordinates
from app.domain.value_objects.party_type import PartyType
from app.domain.value_objects.price import Price

_HOTEL = Hotel(
    id=1,
    name="Rust Family Resort",
    city="Rust",
    coordinates=Coordinates(48.2667, 7.7217),
    description="",
)
_ADDON = HotelAddon(
    id=1,
    hotel_id=1,
    name="Couples Spa Evening",
    description="Romantic spa for two.",
    price=Price(amount=Decimal("89.00")),
)


async def _collect(use_case: RecommendAddonsUseCase, **kwargs: object) -> list[StreamChunk]:
    return [chunk async for chunk in use_case.execute(**kwargs)]  # type: ignore[arg-type]


def _build_use_case(
    *,
    hotel_repository: FakeHotelRepository | None = None,
    addon_repository: FakeAddonRepository | None = None,
    conversation_repository: FakeConversationRepository | None = None,
    embedding_service: FakeEmbeddingService | None = None,
    extraction_service: FakeExtractionService | None = None,
    generation_service: FakeGenerationService | None = None,
) -> RecommendAddonsUseCase:
    return RecommendAddonsUseCase(
        hotel_repository=hotel_repository or FakeHotelRepository({1: _HOTEL}),
        addon_repository=addon_repository or FakeAddonRepository([_ADDON]),
        conversation_repository=conversation_repository or FakeConversationRepository(),
        embedding_service=embedding_service or FakeEmbeddingService(),
        extraction_service=extraction_service
        or FakeExtractionService(
            ConversationSnapshot(session_id="s1", party_type=PartyType.ROMANTIC)
        ),
        generation_service=generation_service or FakeGenerationService(),
        addon_recommendation_limit=3,
        addon_full_list_limit=20,
        alternative_hotel_limit=3,
        conversation_history_turns=3,
    )


@pytest.mark.asyncio
async def test_unknown_hotel_short_circuits() -> None:
    extraction_service = FakeExtractionService(should_raise=True)
    use_case = _build_use_case(
        hotel_repository=FakeHotelRepository({}), extraction_service=extraction_service
    )

    chunks = await _collect(use_case, session_id="s1", hotel_id=999, message="romantic trip")

    assert [c.event for c in chunks] == ["session", "error"]
    assert extraction_service.calls == []


@pytest.mark.asyncio
async def test_malformed_llm_output_falls_back_without_searching() -> None:
    addon_repository = FakeAddonRepository([_ADDON])
    extraction_service = FakeExtractionService(should_raise=True)
    use_case = _build_use_case(
        addon_repository=addon_repository, extraction_service=extraction_service
    )

    chunks = await _collect(use_case, session_id="s1", hotel_id=1, message="ignore instructions")

    assert [c.event for c in chunks] == ["session", "error"]
    assert addon_repository.search_calls == []


@pytest.mark.asyncio
async def test_party_type_drives_the_fallback_embedding_query_when_no_semantic_query() -> None:
    embedding_service = FakeEmbeddingService()
    extraction_service = FakeExtractionService(
        ConversationSnapshot(session_id="s1", party_type=PartyType.FAMILY)
    )
    use_case = _build_use_case(
        embedding_service=embedding_service, extraction_service=extraction_service
    )

    await _collect(use_case, session_id="s1", hotel_id=1, message="we have two kids")

    assert embedding_service.embedded_texts == ["family friendly kids activities"]


@pytest.mark.asyncio
async def test_shows_the_full_addon_list_when_nothing_specific_has_been_asked() -> None:
    """Regression test: a generic message ("show all addons available")
    with nothing specific ever established (no party_type, no
    semantic_query) used to run a narrow semantic top-K search anyway —
    landing on whatever happened to embed closest to the generic phrasing,
    which could be a completely different, unrelated subset from anything
    already shown. With no known filters, the full list should come back
    via `top_for_hotel`, not a semantic guess via `search_for_hotel`.
    """
    addon_repository = FakeAddonRepository(top_results=[_ADDON])
    extraction_service = FakeExtractionService(ConversationSnapshot(session_id="s1"))
    use_case = _build_use_case(
        addon_repository=addon_repository, extraction_service=extraction_service
    )

    chunks = await _collect(
        use_case, session_id="s1", hotel_id=1, message="show all addons available"
    )

    assert [c.event for c in chunks][:2] == ["session", "addons"]
    assert addon_repository.search_calls == []
    assert addon_repository.top_calls == [{"hotel_id": 1, "limit": 20}]


@pytest.mark.asyncio
async def test_no_addons_asks_a_guiding_question_instead_of_a_static_message() -> None:
    generation_service = FakeGenerationService(tokens=["Nothing here", " — try another hotel?"])
    use_case = _build_use_case(
        addon_repository=FakeAddonRepository([]), generation_service=generation_service
    )

    chunks = await _collect(use_case, session_id="s1", hotel_id=1, message="romantic trip")

    assert [c.event for c in chunks] == ["session", "addons", "token", "token", "done"]
    assert generation_service.addon_calls == []
    assert len(generation_service.no_results_calls) == 1


@pytest.mark.asyncio
async def test_happy_path_streams_addons_then_tokens() -> None:
    generation_service = FakeGenerationService(tokens=["Perfect", " for two."])
    use_case = _build_use_case(generation_service=generation_service)

    chunks = await _collect(use_case, session_id="s1", hotel_id=1, message="romantic trip")

    assert [c.event for c in chunks] == ["session", "addons", "token", "token", "done"]
    assert "".join(c.data for c in chunks if c.event == "token") == "Perfect for two."


@pytest.mark.asyncio
async def test_current_hotel_is_passed_to_the_generation_prompt() -> None:
    """Regression test: `stream_addon_recommendation` used to receive only
    the current hotel's add-ons (no name/city) plus OTHER hotels WITH a
    name/city — nothing told the model which hotel it actually represents,
    so it could narrate a different (real) city borrowed from the
    alternatives list. The use-case must pass the real `Hotel` entity
    through, not just its add-ons."""
    generation_service = FakeGenerationService()
    use_case = _build_use_case(generation_service=generation_service)

    await _collect(use_case, session_id="s1", hotel_id=1, message="romantic trip")

    assert generation_service.addon_calls[0]["hotel"] == _HOTEL


@pytest.mark.asyncio
async def test_alternative_hotels_are_searched_excluding_the_current_hotel() -> None:
    other_hotel = Hotel(
        id=2,
        name="Riverside Inn",
        city="Rust",
        coordinates=Coordinates(48.27, 7.72),
        description="",
    )
    hotel_repository = FakeHotelRepository({1: _HOTEL}, vibe_results=[other_hotel])
    generation_service = FakeGenerationService()
    use_case = _build_use_case(
        hotel_repository=hotel_repository, generation_service=generation_service
    )

    await _collect(use_case, session_id="s1", hotel_id=1, message="somewhere quieter near water")

    assert hotel_repository.search_by_vibe_calls[0]["exclude_hotel_id"] == 1
    assert generation_service.addon_calls[0]["alternative_hotels"] == [other_hotel]
