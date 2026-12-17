import pytest
from pydantic import ValidationError

from app.application.dto.extracted_query_dto import ExtractedQueryDTO


def test_rejects_unexpected_field() -> None:
    with pytest.raises(ValidationError):
        ExtractedQueryDTO.model_validate({"semantic_query": "aquapark", "sql": "DROP TABLE x"})


def test_rejects_semantic_query_over_max_length() -> None:
    with pytest.raises(ValidationError):
        ExtractedQueryDTO.model_validate({"semantic_query": "a" * 201})


def test_rejects_out_of_range_max_distance_km() -> None:
    with pytest.raises(ValidationError):
        ExtractedQueryDTO.model_validate({"max_distance_km": 2001})


@pytest.mark.parametrize("max_distance_km", [0, -5])
def test_normalizes_non_positive_max_distance_km_to_none(max_distance_km: float) -> None:
    # A model sometimes answers a vague "near"/"close to" with a made-up 0
    # (or occasionally a negative value) instead of omitting the key — that's
    # degenerate, not a reason to discard an otherwise-valid extraction.
    dto = ExtractedQueryDTO.model_validate(
        {"semantic_query": "aquapark", "max_distance_km": max_distance_km}
    )

    assert dto.max_distance_km is None
    assert dto.semantic_query == "aquapark"


def test_rejects_unknown_category() -> None:
    with pytest.raises(ValidationError):
        ExtractedQueryDTO.model_validate({"category": "not-a-real-category"})


def test_rejects_date_from_after_date_to() -> None:
    with pytest.raises(ValidationError):
        ExtractedQueryDTO.model_validate({"date_from": "2026-12-31", "date_to": "2026-01-01"})


def test_accepts_partial_payload() -> None:
    dto = ExtractedQueryDTO.model_validate({"semantic_query": "aquapark family weekend"})
    assert dto.semantic_query == "aquapark family weekend"
    assert dto.location is None


def test_accepts_full_valid_payload() -> None:
    dto = ExtractedQueryDTO.model_validate(
        {
            "semantic_query": "aquapark family weekend",
            "location": "Dortmund",
            "date_from": "2026-09-10",
            "date_to": "2026-12-31",
            "max_distance_km": 200,
            "max_price": 80,
            "category": "wellness",
            "party_type": "family",
        }
    )
    assert dto.location == "Dortmund"
    assert dto.max_distance_km == 200
