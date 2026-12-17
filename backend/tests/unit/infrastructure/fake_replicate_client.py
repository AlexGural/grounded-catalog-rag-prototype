from collections.abc import AsyncIterator
from typing import Any, TypedDict


class ReplicateCall(TypedDict):
    model: str
    input: dict[str, Any]


class FakeReplicateClient:
    """Stands in for `ReplicateClientProtocol` — records every call's
    `input` dict so tests can assert on exactly what was sent, without any
    network call.
    """

    def __init__(self, response: str = "", *, raises: Exception | None = None) -> None:
        self.response = response
        self.raises = raises
        self.calls: list[ReplicateCall] = []

    async def async_run(self, model: str, input: dict[str, Any]) -> str:  # noqa: A002
        self.calls.append({"model": model, "input": input})
        if self.raises is not None:
            raise self.raises
        return self.response

    async def async_stream(self, model: str, input: dict[str, Any]) -> AsyncIterator[str]:  # noqa: A002
        self.calls.append({"model": model, "input": input})
        if self.raises is not None:
            raise self.raises
        return self._iter_response()

    async def _iter_response(self) -> AsyncIterator[str]:
        for chunk in self.response:
            yield chunk
