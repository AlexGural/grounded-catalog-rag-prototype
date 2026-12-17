from collections.abc import AsyncIterator
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

import pytest

from app.domain.entities.hotel import Hotel
from app.domain.entities.hotel_addon import HotelAddon
from app.domain.value_objects.conversation_snapshot import ConversationSnapshot
from app.domain.value_objects.coordinates import Coordinates
from app.domain.value_objects.party_type import PartyType
from app.domain.value_objects.price import Price
from app.infrastructure.llm.replicate_generation_service import ReplicateGenerationService

_HOTEL = Hotel(
    id=1,
    name="Hotel Test",
    city="Berlin",
    coordinates=Coordinates(latitude=52.52, longitude=13.405),
    description="A test hotel.",
)
_ADDONS = [HotelAddon(id=1, hotel_id=1, name="Spa", description="Relax", price=Price(Decimal(10)))]


@dataclass
class _FakeEventType:
    value: str


@dataclass
class _FakeSseEvent:
    """Mimics the SDK's `ServerSentEvent` shape (an `event`/`data` pair), but —
    unlike the real SDK — `__str__` does NOT filter by event type. This is what
    makes the test meaningful: it fails if `_stream` goes back to trusting
    `str(event)` alone, since that would leak `data` for every event type.
    """

    event: _FakeEventType
    data: str

    def __str__(self) -> str:
        return self.data


class _FakeSseClient:
    def __init__(self, events: list[_FakeSseEvent]) -> None:
        self._events = events
        self.calls: list[dict[str, Any]] = []

    async def async_run(self, model: str, input: dict[str, Any]) -> Any:  # noqa: A002
        raise NotImplementedError

    async def async_stream(self, model: str, input: dict[str, Any]) -> AsyncIterator[Any]:  # noqa: A002
        self.calls.append(input)
        return self._iter()

    async def _iter(self) -> AsyncIterator[_FakeSseEvent]:
        for event in self._events:
            yield event


@pytest.mark.asyncio
async def test_only_output_events_are_yielded_as_tokens() -> None:
    client = _FakeSseClient(
        [
            _FakeSseEvent(_FakeEventType("logs"), "starting prediction...\n"),
            _FakeSseEvent(_FakeEventType("output"), "Hello"),
            _FakeSseEvent(_FakeEventType("output"), " there"),
            _FakeSseEvent(_FakeEventType("done"), ""),
        ]
    )
    service = ReplicateGenerationService(client=client, model="test-model", max_tokens=150)

    tokens = [t async for t in service.stream_greeting(hotel=_HOTEL, addons=_ADDONS)]

    assert tokens == ["Hello", " there"]


@pytest.mark.asyncio
async def test_configured_max_tokens_reaches_the_request() -> None:
    # A non-default value, not 150 — proves the constructor argument is
    # actually threaded through to the client call, not just accepted and
    # ignored (150 would pass even if the field were silently unused).
    client = _FakeSseClient([_FakeSseEvent(_FakeEventType("output"), "Hi")])
    service = ReplicateGenerationService(client=client, model="test-model", max_tokens=42)

    async for _ in service.stream_greeting(hotel=_HOTEL, addons=_ADDONS):
        pass

    assert client.calls[0]["max_tokens"] == 42


@pytest.mark.asyncio
async def test_no_results_guidance_puts_known_filters_in_the_system_prompt() -> None:
    client = _FakeSseClient([_FakeSseEvent(_FakeEventType("output"), "Try a wider date range?")])
    service = ReplicateGenerationService(client=client, model="test-model", max_tokens=150)
    snapshot = ConversationSnapshot(session_id="s1", semantic_query="aquapark", location="Munich")

    tokens = [
        t
        async for t in service.stream_no_results_guidance(
            user_message="anything cheaper?", snapshot=snapshot
        )
    ]

    assert tokens == ["Try a wider date range?"]
    system_prompt = client.calls[0]["system_prompt"]
    assert '"semantic_query": "aquapark"' in system_prompt
    assert '"location": "Munich"' in system_prompt
    # Separate fields, never concatenated — same prompt-injection guard as elsewhere.
    assert client.calls[0]["prompt"] == "anything cheaper?"


@pytest.mark.asyncio
async def test_addon_recommendation_includes_known_filters_in_the_system_prompt() -> None:
    """Regression test: the addon prompt had no way to know the guest's
    party_type (e.g. family), so it could never proactively suggest a
    matching add-on unless the guest already asked outright."""
    client = _FakeSseClient(
        [_FakeSseEvent(_FakeEventType("output"), "Traveling with kids? We have a welcome pack!")]
    )
    service = ReplicateGenerationService(client=client, model="test-model", max_tokens=150)
    snapshot = ConversationSnapshot(session_id="s1", party_type=PartyType.FAMILY)

    async for _ in service.stream_addon_recommendation(
        user_message="what do you recommend?", snapshot=snapshot, hotel=_HOTEL, addons=_ADDONS
    ):
        pass

    system_prompt = client.calls[0]["system_prompt"]
    assert '"party_type": "family"' in system_prompt


@pytest.mark.asyncio
async def test_addon_recommendation_names_the_current_hotel_in_the_system_prompt() -> None:
    """Regression test: the model was never told which hotel it currently
    represents (only its add-ons in isolation, while "other hotels" DID
    include a name+city) — easy to misattribute a different city to the
    current hotel when narrating a reply. Grounding it explicitly closes
    that gap."""
    client = _FakeSseClient([_FakeSseEvent(_FakeEventType("output"), "Sounds lovely!")])
    service = ReplicateGenerationService(client=client, model="test-model", max_tokens=150)
    snapshot = ConversationSnapshot(session_id="s1")

    async for _ in service.stream_addon_recommendation(
        user_message="what do you recommend?", snapshot=snapshot, hotel=_HOTEL, addons=_ADDONS
    ):
        pass

    system_prompt = client.calls[0]["system_prompt"]
    assert _HOTEL.name in system_prompt
    assert _HOTEL.city in system_prompt


@pytest.mark.asyncio
async def test_no_results_guidance_includes_nearby_hotels_when_given() -> None:
    """Regression test: a zero-result reply used to have no way to mention a
    real, relevant hotel even when one existed nearby (e.g. "rest near
    Aachen" with a real Altstadt Hotel Aachen just sitting unused)."""
    client = _FakeSseClient([_FakeSseEvent(_FakeEventType("output"), "Altstadt Hotel is nearby!")])
    service = ReplicateGenerationService(client=client, model="test-model", max_tokens=150)
    snapshot = ConversationSnapshot(session_id="s1")

    async for _ in service.stream_no_results_guidance(
        user_message="rest near aachen",
        snapshot=snapshot,
        nearby_hotels=[_HOTEL],
        nearby_hotel_addons=_ADDONS,
    ):
        pass

    system_prompt = client.calls[0]["system_prompt"]
    assert _HOTEL.name in system_prompt
    assert "Spa" in system_prompt


@pytest.mark.asyncio
async def test_search_response_sends_the_actual_latest_message_not_the_stored_filter() -> None:
    """Regression test: the prompt used to be `snapshot.semantic_query` (the
    accumulated filter, e.g. "concert"), so a follow-up like "cool" or "tell
    me more" was invisible to the model — every reply just re-described the
    same results as if the query had been repeated verbatim.
    """
    client = _FakeSseClient([_FakeSseEvent(_FakeEventType("output"), "Glad you like it!")])
    service = ReplicateGenerationService(client=client, model="test-model", max_tokens=150)
    snapshot = ConversationSnapshot(session_id="s1", semantic_query="concert")

    tokens = [
        t
        async for t in service.stream_search_response(
            user_message="cool", snapshot=snapshot, experiences=[]
        )
    ]

    assert tokens == ["Glad you like it!"]
    assert client.calls[0]["prompt"] == "cool"


@pytest.mark.asyncio
async def test_search_response_includes_conversation_history_in_the_system_prompt() -> None:
    client = _FakeSseClient([_FakeSseEvent(_FakeEventType("output"), "ok")])
    service = ReplicateGenerationService(client=client, model="test-model", max_tokens=150)
    snapshot = ConversationSnapshot(
        session_id="s1",
        semantic_query="concert",
        history=("User: I want a concert", "Assistant: Here are two great picks!"),
    )

    async for _ in service.stream_search_response(
        user_message="cool", snapshot=snapshot, experiences=[]
    ):
        pass

    system_prompt = client.calls[0]["system_prompt"]
    assert "User: I want a concert" in system_prompt
    assert "Assistant: Here are two great picks!" in system_prompt


@pytest.mark.asyncio
async def test_string_only_stream_still_yields_every_chunk() -> None:
    """Guards the test double used by the extraction/other generation tests
    (`FakeReplicateClient`), which yields plain `str` chunks with no `.event`
    attribute at all — the filter must not treat "no discriminant" as "drop it".
    """

    class _PlainStringClient:
        async def async_run(self, model: str, input: dict[str, Any]) -> Any:  # noqa: A002
            raise NotImplementedError

        async def async_stream(
            self,
            model: str,
            input: dict[str, Any],  # noqa: A002
        ) -> AsyncIterator[Any]:
            return self._iter()

        async def _iter(self) -> AsyncIterator[str]:
            for chunk in ["Hel", "lo"]:
                yield chunk

    service = ReplicateGenerationService(
        client=_PlainStringClient(), model="test-model", max_tokens=150
    )

    tokens = [t async for t in service.stream_greeting(hotel=_HOTEL, addons=_ADDONS)]

    assert tokens == ["Hel", "lo"]
