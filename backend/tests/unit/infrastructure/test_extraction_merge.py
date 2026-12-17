import pytest
from tests.unit.infrastructure.fake_city_repository import DORTMUND, FakeCityRepository

from app.application.dto.extracted_query_dto import ExtractedQueryDTO
from app.domain.value_objects.category import Category
from app.domain.value_objects.conversation_snapshot import ConversationSnapshot
from app.infrastructure.llm.extraction_merge import merge_extracted_dto


@pytest.mark.asyncio
async def test_omitted_key_keeps_the_prior_value() -> None:
    prior = ConversationSnapshot(session_id="s1", category=Category.FREIZEITPARK)
    dto = ExtractedQueryDTO.model_validate({"semantic_query": "cool"})

    merged = await merge_extracted_dto(
        session_id="s1", prior=prior, dto=dto, city_repository=FakeCityRepository()
    )

    assert merged.category == Category.FREIZEITPARK


@pytest.mark.asyncio
async def test_explicit_null_clears_the_prior_value() -> None:
    """Regression test for the "maybe smth else near hamburg" loop: without
    this, a category set on turn 1 could never be dropped on a later turn,
    so the search kept re-running against a filter the user tried to move
    away from — same reply every time, no visible progress.
    """
    prior = ConversationSnapshot(session_id="s1", category=Category.FREIZEITPARK)
    dto = ExtractedQueryDTO.model_validate({"category": None})

    merged = await merge_extracted_dto(
        session_id="s1", prior=prior, dto=dto, city_repository=FakeCityRepository()
    )

    assert merged.category is None


@pytest.mark.asyncio
async def test_explicitly_clearing_location_also_clears_reference_coordinates() -> None:
    prior = ConversationSnapshot(
        session_id="s1", location="Dortmund", reference_coordinates=DORTMUND.coordinates
    )
    dto = ExtractedQueryDTO.model_validate({"location": None})

    merged = await merge_extracted_dto(
        session_id="s1", prior=prior, dto=dto, city_repository=FakeCityRepository()
    )

    assert merged.location is None
    assert merged.reference_coordinates is None


@pytest.mark.asyncio
async def test_new_location_still_resolves_coordinates_as_before() -> None:
    dto = ExtractedQueryDTO.model_validate({"location": "Dortmund"})

    merged = await merge_extracted_dto(
        session_id="s1", prior=None, dto=dto, city_repository=FakeCityRepository()
    )

    assert merged.reference_coordinates == DORTMUND.coordinates
