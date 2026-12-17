import json
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Literal, final

StreamEventType = Literal[
    "session", "results", "addons", "hotel_packages", "token", "error", "done"
]


@final
@dataclass(frozen=True)
class StreamChunk:
    """One SSE frame — `data` is already a JSON (or plain text, for tokens) string."""

    event: StreamEventType
    data: str

    @classmethod
    def session(cls, session_id: str) -> "StreamChunk":
        return cls(event="session", data=json.dumps({"session_id": session_id}))

    @classmethod
    def error(cls, message: str) -> "StreamChunk":
        return cls(event="error", data=json.dumps({"message": message}))

    @classmethod
    def token(cls, text: str) -> "StreamChunk":
        return cls(event="token", data=text)

    @classmethod
    def done(cls) -> "StreamChunk":
        return cls(event="done", data="")


async def stream_tokens_safely(tokens: AsyncIterator[str]) -> AsyncIterator[StreamChunk]:
    """Turns a token stream into chunks, always ending in `error` or `done` — never a crash."""
    try:
        async for token in tokens:
            yield StreamChunk.token(token)
    except Exception:
        yield StreamChunk.error("The AI service is temporarily unavailable — please try again.")
        return
    yield StreamChunk.done()
