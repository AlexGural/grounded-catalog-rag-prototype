from collections.abc import AsyncIterator
from typing import Any, TypedDict


class OpenAICall(TypedDict):
    model: str
    messages: list[dict[str, str]]
    extra: dict[str, Any]


class FakeOpenAIClient:
    """Stands in for `OpenAIClientProtocol` — records every call so tests
    can assert on exactly what was sent, without any network call.
    """

    def __init__(self, response: str = "", *, raises: Exception | None = None) -> None:
        self.response = response
        self.raises = raises
        self.calls: list[OpenAICall] = []

    async def complete(
        self,
        *,
        model: str,
        messages: list[dict[str, str]],
        temperature: float,
        max_tokens: int,
        json_mode: bool = False,
    ) -> str:
        self.calls.append(
            {
                "model": model,
                "messages": messages,
                "extra": {
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                    "json_mode": json_mode,
                },
            }
        )
        if self.raises is not None:
            raise self.raises
        return self.response

    async def stream_complete(
        self, *, model: str, messages: list[dict[str, str]], max_tokens: int
    ) -> AsyncIterator[str]:
        self.calls.append(
            {"model": model, "messages": messages, "extra": {"max_tokens": max_tokens}}
        )
        if self.raises is not None:
            raise self.raises
        for chunk in self.response:
            yield chunk
