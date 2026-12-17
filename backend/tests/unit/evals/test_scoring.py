"""The eval scorers are code that grades code: a bug here produces confident, wrong numbers.

Cases covered:
- a fully correct snapshot passes every field
- a filter the case didn't ask for (hallucinated) fails that field
- `ignore_fields` are not scored at all
- semantic_query: keyword match is case-insensitive; expected-empty fails on any text
- location ignores case and surrounding whitespace, but not a different city
- numbers: Decimal price vs float label compare equal; a different number fails
- rank metrics: first relevant rank, reciprocal rank, hit@k on a miss
- nearest-rank percentile on small samples
"""

from datetime import date
from decimal import Decimal

import pytest

from app.domain.value_objects.category import Category
from app.domain.value_objects.conversation_snapshot import ConversationSnapshot
from app.domain.value_objects.party_type import PartyType
from app.domain.value_objects.price import Price
from evals.extraction_case import ExtractionCase
from evals.scoring import (
    first_relevant_rank,
    hit_at_k,
    percentile,
    reciprocal_rank,
    score_extraction,
)


def _case(**fields: object) -> ExtractionCase:
    return ExtractionCase.model_validate(
        {"id": "c", "tags": ["t"], "turns": [{"user": "hi"}], **fields}
    )


def _failed(case: ExtractionCase, snapshot: ConversationSnapshot) -> set[str]:
    return {verdict.field for verdict in score_extraction(case, snapshot) if not verdict.passed}


def test_fully_correct_snapshot_passes_every_field() -> None:
    case = _case(
        semantic_query=["aqua"],
        category="wellness",
        location="Berlin",
        date_from="2027-06-01",
        date_to="2027-06-30",
        max_price=50,
        max_distance_km=100,
        party_type="family",
    )
    snapshot = ConversationSnapshot(
        session_id="s",
        semantic_query="Aquapark",
        category=Category.WELLNESS,
        location="Berlin",
        date_from=date(2027, 6, 1),
        date_to=date(2027, 6, 30),
        max_price=Price(amount=Decimal("50.00")),
        max_distance_km=100.0,
        party_type=PartyType.FAMILY,
    )

    verdicts = score_extraction(case, snapshot)

    assert len(verdicts) == 8
    assert all(verdict.passed for verdict in verdicts)


def test_a_filter_the_case_did_not_ask_for_fails() -> None:
    case = _case(category="zoo", location="Berlin")
    snapshot = ConversationSnapshot(
        session_id="s", category=Category.ZOO, location="Berlin", max_distance_km=0.5
    )

    assert _failed(case, snapshot) == {"max_distance_km"}


def test_ignored_fields_are_not_scored() -> None:
    case = _case(category="zoo", ignore_fields=["semantic_query", "location"])
    snapshot = ConversationSnapshot(
        session_id="s", category=Category.ZOO, semantic_query="anything", location="Mars"
    )

    verdicts = score_extraction(case, snapshot)

    assert {verdict.field for verdict in verdicts}.isdisjoint({"semantic_query", "location"})
    assert all(verdict.passed for verdict in verdicts)


def test_semantic_query_matches_any_keyword_case_insensitively() -> None:
    case = _case(semantic_query=["koenig", "lion king"])

    assert (
        _failed(case, ConversationSnapshot(session_id="s", semantic_query="The LION KING")) == set()
    )
    assert "semantic_query" in _failed(
        case, ConversationSnapshot(session_id="s", semantic_query="Starlight Express")
    )


def test_semantic_query_expected_empty_fails_on_any_text() -> None:
    case = _case()

    assert "semantic_query" in _failed(
        case, ConversationSnapshot(session_id="s", semantic_query="events")
    )


def test_location_ignores_case_and_whitespace_but_not_a_different_city() -> None:
    case = _case(location="Cologne")

    assert _failed(case, ConversationSnapshot(session_id="s", location="  cologne ")) == set()
    assert "location" in _failed(case, ConversationSnapshot(session_id="s", location="Köln"))


@pytest.mark.parametrize(("actual", "passes"), [("30", True), ("30.00", True), ("31", False)])
def test_price_compares_decimal_amount_to_float_label(actual: str, passes: bool) -> None:
    case = _case(max_price=30)
    snapshot = ConversationSnapshot(session_id="s", max_price=Price(amount=Decimal(actual)))

    assert ("max_price" not in _failed(case, snapshot)) is passes


def test_first_relevant_rank_is_one_based_and_none_on_a_miss() -> None:
    titles = ["Europa-Park", "Phantasialand", "Zoo Berlin Safari"]

    assert first_relevant_rank(titles, {"Zoo Berlin Safari", "Cologne Zoo"}) == 3
    assert first_relevant_rank(titles, {"Jazz Night"}) is None
    assert first_relevant_rank([], {"Jazz Night"}) is None


def test_reciprocal_rank_and_hit_at_k() -> None:
    assert reciprocal_rank(1) == 1.0
    assert reciprocal_rank(4) == 0.25
    assert reciprocal_rank(None) == 0.0
    assert hit_at_k(3, 3) is True
    assert hit_at_k(4, 3) is False
    assert hit_at_k(None, 3) is False


def test_percentile_uses_nearest_rank() -> None:
    values = [10.0, 20.0, 30.0, 40.0]

    assert percentile(values, 50) == 20.0
    assert percentile(values, 95) == 40.0
    assert percentile([], 50) == 0.0
