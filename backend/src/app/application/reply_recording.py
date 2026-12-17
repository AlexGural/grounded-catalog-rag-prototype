from collections.abc import AsyncIterator

from app.application.dto.stream_chunk import StreamChunk, stream_tokens_safely
from app.domain.repositories.conversation_repository import ConversationRepository
from app.domain.value_objects.conversation_snapshot import ConversationSnapshot


async def stream_and_record(
    tokens: AsyncIterator[str],
    *,
    conversation_repository: ConversationRepository,
    snapshot: ConversationSnapshot,
    user_message: str,
    max_history_turns: int,
) -> AsyncIterator[StreamChunk]:
    """Wraps `stream_tokens_safely`, then persists the turn to history — only on a real `done`."""
    reply_parts: list[str] = []
    succeeded = False
    async for chunk in stream_tokens_safely(tokens):
        if chunk.event == "token":
            reply_parts.append(chunk.data)
        elif chunk.event == "done":
            succeeded = True
        yield chunk

    if succeeded and reply_parts:
        updated = snapshot.with_reply(
            user_message=user_message,
            assistant_reply="".join(reply_parts),
            max_history_turns=max_history_turns,
        )
        await conversation_repository.save(updated)
