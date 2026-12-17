from collections.abc import AsyncIterator

import pytest
from tests.unit.application.fakes import FakeConversationRepository

from app.application.reply_recording import stream_and_record
from app.domain.value_objects.conversation_snapshot import ConversationSnapshot


async def _tokens(*values: str, fail_after: int | None = None) -> AsyncIterator[str]:
    for i, value in enumerate(values):
        if fail_after is not None and i >= fail_after:
            raise ConnectionError("simulated outage")
        yield value


@pytest.mark.asyncio
async def test_records_the_completed_turn_on_success() -> None:
    conversation_repository = FakeConversationRepository()
    snapshot = ConversationSnapshot(session_id="s1", semantic_query="concert")

    chunks = [
        chunk
        async for chunk in stream_and_record(
            _tokens("Great", " pick!"),
            conversation_repository=conversation_repository,
            snapshot=snapshot,
            user_message="cool",
            max_history_turns=3,
        )
    ]

    assert [c.event for c in chunks] == ["token", "token", "done"]
    saved = await conversation_repository.get("s1")
    assert saved is not None
    assert saved.history == ("User: cool", "Assistant: Great pick!")


@pytest.mark.asyncio
async def test_does_not_record_a_turn_that_failed_mid_stream() -> None:
    conversation_repository = FakeConversationRepository()
    snapshot = ConversationSnapshot(session_id="s1", semantic_query="concert")

    chunks = [
        chunk
        async for chunk in stream_and_record(
            _tokens("Great", " pick!", fail_after=1),
            conversation_repository=conversation_repository,
            snapshot=snapshot,
            user_message="cool",
            max_history_turns=3,
        )
    ]

    assert [c.event for c in chunks] == ["token", "error"]
    assert await conversation_repository.get("s1") is None


@pytest.mark.asyncio
async def test_all_yielded_chunks_are_passed_through_unchanged() -> None:
    conversation_repository = FakeConversationRepository()
    snapshot = ConversationSnapshot(session_id="s1")

    chunks = [
        chunk.data
        async for chunk in stream_and_record(
            _tokens("a", "b", "c"),
            conversation_repository=conversation_repository,
            snapshot=snapshot,
            user_message="hi",
            max_history_turns=3,
        )
        if chunk.event == "token"
    ]

    assert chunks == ["a", "b", "c"]
