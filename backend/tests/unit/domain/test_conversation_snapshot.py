from datetime import date
from decimal import Decimal

import pytest

from app.domain.value_objects.category import Category
from app.domain.value_objects.conversation_snapshot import ConversationSnapshot
from app.domain.value_objects.coordinates import Coordinates
from app.domain.value_objects.party_type import PartyType
from app.domain.value_objects.price import Price


def test_rejects_empty_session_id() -> None:
    with pytest.raises(ValueError, match="session_id"):
        ConversationSnapshot(session_id="")


def test_rejects_non_positive_max_distance_km() -> None:
    with pytest.raises(ValueError, match="max_distance_km"):
        ConversationSnapshot(session_id="s1", max_distance_km=0)


def test_rejects_date_from_after_date_to() -> None:
    with pytest.raises(ValueError, match="must not be after"):
        ConversationSnapshot(session_id="s1", date_from=date(2026, 6, 10), date_to=date(2026, 6, 1))


def test_known_filters_omits_unset_fields() -> None:
    snapshot = ConversationSnapshot(session_id="s1", semantic_query="aquapark")

    assert snapshot.known_filters() == {"semantic_query": "aquapark"}


def test_known_filters_includes_every_set_field_as_a_primitive_string() -> None:
    snapshot = ConversationSnapshot(
        session_id="s1",
        semantic_query="aquapark",
        category=Category.WELLNESS,
        location="Munich",
        date_from=date(2026, 6, 1),
        date_to=date(2026, 6, 10),
        max_price=Price(amount=Decimal("50.00")),
        max_distance_km=30.0,
        party_type=PartyType.FAMILY,
    )

    assert snapshot.known_filters() == {
        "semantic_query": "aquapark",
        "category": "wellness",
        "location": "Munich",
        "date_from": "2026-06-01",
        "date_to": "2026-06-10",
        "max_distance_km": "30.0",
        "max_price": "50.00",
        "party_type": "family",
    }


def test_has_semantic_intent_is_false_with_only_logistics_known() -> None:
    snapshot = ConversationSnapshot(
        session_id="s1", location="Munich", max_price=Price(Decimal(50))
    )

    assert snapshot.has_semantic_intent is False


def test_has_semantic_intent_is_true_with_a_semantic_query() -> None:
    snapshot = ConversationSnapshot(session_id="s1", semantic_query="aquapark")

    assert snapshot.has_semantic_intent is True


def test_has_semantic_intent_is_true_with_a_category() -> None:
    snapshot = ConversationSnapshot(session_id="s1", category=Category.WELLNESS)

    assert snapshot.has_semantic_intent is True


def test_has_semantic_intent_is_true_with_a_party_type() -> None:
    snapshot = ConversationSnapshot(session_id="s1", party_type=PartyType.FAMILY)

    assert snapshot.has_semantic_intent is True


def test_merged_with_fills_in_an_empty_snapshot() -> None:
    empty = ConversationSnapshot(session_id="s1")

    merged = empty.merged_with(
        semantic_query="aquapark family weekend",
        category=Category.WELLNESS,
        location="Munich",
        date_from=None,
        date_to=None,
        max_price=None,
        reference_coordinates=None,
        max_distance_km=None,
        party_type=None,
    )

    assert merged.semantic_query == "aquapark family weekend"
    assert merged.category == Category.WELLNESS
    assert merged.location == "Munich"
    assert merged.session_id == "s1"


def test_merged_with_keeps_prior_value_for_fields_not_mentioned_this_turn() -> None:
    prior = ConversationSnapshot(
        session_id="s1", semantic_query="aquapark", max_distance_km=50, party_type=PartyType.FAMILY
    )

    merged = prior.merged_with(
        semantic_query=None,
        category=None,
        location="Munich",
        date_from=None,
        date_to=None,
        max_price=None,
        reference_coordinates=None,
        max_distance_km=None,
        party_type=None,
    )

    assert merged.semantic_query == "aquapark"
    assert merged.max_distance_km == 50
    assert merged.party_type == PartyType.FAMILY
    assert merged.location == "Munich"


def test_merged_with_lets_a_new_turn_override_a_prior_value() -> None:
    prior = ConversationSnapshot(session_id="s1", party_type=PartyType.BUSINESS)

    merged = prior.merged_with(
        semantic_query=None,
        category=None,
        location=None,
        date_from=None,
        date_to=None,
        max_price=Price(amount=Decimal("50.00")),
        reference_coordinates=None,
        max_distance_km=None,
        party_type=PartyType.ROMANTIC,
    )

    assert merged.party_type == PartyType.ROMANTIC
    assert merged.max_price == Price(amount=Decimal("50.00"))


def test_merged_with_takes_reference_coordinates_as_given_not_kept_from_prior() -> None:
    """Unlike every other field, a `None` here must win outright — the
    caller (which alone resolves city names) uses `None` specifically to
    mean "the mentioned city couldn't be resolved", not "unmentioned".
    """
    prior = ConversationSnapshot(
        session_id="s1", reference_coordinates=Coordinates(latitude=48.3059, longitude=11.9075)
    )

    merged = prior.merged_with(
        semantic_query=None,
        category=None,
        location="Nowhereville",
        date_from=None,
        date_to=None,
        max_price=None,
        reference_coordinates=None,
        max_distance_km=None,
        party_type=None,
    )

    assert merged.reference_coordinates is None


def test_with_reply_appends_the_turn() -> None:
    snapshot = ConversationSnapshot(session_id="s1")

    updated = snapshot.with_reply(
        user_message="concert please", assistant_reply="Sure, here!", max_history_turns=3
    )

    assert updated.history == ("User: concert please", "Assistant: Sure, here!")


def test_with_reply_trims_to_the_configured_number_of_exchanges() -> None:
    # Uses a value other than the old hardcoded default (3) to prove the
    # trim window is actually driven by the argument, not a leftover constant.
    snapshot = ConversationSnapshot(session_id="s1")

    for i in range(5):
        snapshot = snapshot.with_reply(
            user_message=f"msg {i}", assistant_reply=f"reply {i}", max_history_turns=2
        )

    # Only the last 2 (user, assistant) pairs survive — 4 lines, not 10.
    assert len(snapshot.history) == 4
    assert snapshot.history[0] == "User: msg 3"
    assert snapshot.history[-1] == "Assistant: reply 4"


def test_merged_with_preserves_history() -> None:
    prior = ConversationSnapshot(session_id="s1").with_reply(
        user_message="concert please", assistant_reply="Sure, here!", max_history_turns=3
    )

    merged = prior.merged_with(
        semantic_query="cool",
        category=None,
        location=None,
        date_from=None,
        date_to=None,
        max_price=None,
        reference_coordinates=None,
        max_distance_km=None,
        party_type=None,
    )

    assert merged.history == ("User: concert please", "Assistant: Sure, here!")


def test_cleared_field_resets_to_none_instead_of_keeping_prior() -> None:
    """Regression test: "maybe something else" should actually drop the
    previously-known category, not silently keep re-searching for it —
    that was the demo-breaking loop this whole mechanism was built to fix.
    """
    prior = ConversationSnapshot(session_id="s1", category=Category.FREIZEITPARK)

    merged = prior.merged_with(
        semantic_query=None,
        category=None,
        location=None,
        date_from=None,
        date_to=None,
        max_price=None,
        reference_coordinates=None,
        max_distance_km=None,
        party_type=None,
        cleared_fields=frozenset({"category"}),
    )

    assert merged.category is None


def test_clearing_one_field_does_not_affect_others() -> None:
    prior = ConversationSnapshot(
        session_id="s1", category=Category.FREIZEITPARK, semantic_query="aquapark"
    )

    merged = prior.merged_with(
        semantic_query=None,
        category=None,
        location=None,
        date_from=None,
        date_to=None,
        max_price=None,
        reference_coordinates=None,
        max_distance_km=None,
        party_type=None,
        cleared_fields=frozenset({"category"}),
    )

    assert merged.category is None
    assert merged.semantic_query == "aquapark"
