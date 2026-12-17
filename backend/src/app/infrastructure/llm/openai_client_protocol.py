from collections.abc import AsyncIterator
from typing import Protocol


class OpenAIClientProtocol(Protocol):
    async def complete(
        self,
        *,
        model: str,
        messages: list[dict[str, str]],
        temperature: float,
        max_tokens: int,
        json_mode: bool = False,
    ) -> str: ...

    def stream_complete(
        self, *, model: str, messages: list[dict[str, str]], max_tokens: int
    ) -> AsyncIterator[str]: ...
