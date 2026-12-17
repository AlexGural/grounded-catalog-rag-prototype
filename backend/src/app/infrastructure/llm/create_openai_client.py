from collections.abc import AsyncIterator
from typing import Any, cast

from openai import AsyncOpenAI

from app.infrastructure.llm.openai_client_protocol import OpenAIClientProtocol


class _OpenAIClientAdapter:
    """Adapts the SDK's `chat.completions.create` to a flat `complete`/`stream_complete` shape."""

    def __init__(self, client: AsyncOpenAI) -> None:
        self._client = client

    async def complete(
        self,
        *,
        model: str,
        messages: list[dict[str, str]],
        temperature: float,
        max_tokens: int,
        json_mode: bool = False,
    ) -> str:
        extra: dict[str, Any] = {"response_format": {"type": "json_object"}} if json_mode else {}
        response = await self._client.chat.completions.create(
            model=model,
            messages=cast(Any, messages),
            temperature=temperature,
            max_tokens=max_tokens,
            **extra,
        )
        return response.choices[0].message.content or ""

    async def stream_complete(
        self, *, model: str, messages: list[dict[str, str]], max_tokens: int
    ) -> AsyncIterator[str]:
        stream = await self._client.chat.completions.create(
            model=model,
            messages=cast(Any, messages),
            max_tokens=max_tokens,
            stream=True,
        )
        async for chunk in stream:
            delta = chunk.choices[0].delta.content
            if delta:
                yield delta


def create_openai_client(api_key: str) -> OpenAIClientProtocol:
    return _OpenAIClientAdapter(AsyncOpenAI(api_key=api_key))
