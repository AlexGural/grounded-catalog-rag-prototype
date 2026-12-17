from collections.abc import AsyncIterator
from typing import Any, Protocol


class ReplicateClientProtocol(Protocol):
    """The subset of `replicate.Client` this app calls — injectable so tests can supply a fake."""

    async def async_run(self, model: str, input: dict[str, Any]) -> Any: ...
    async def async_stream(self, model: str, input: dict[str, Any]) -> AsyncIterator[Any]: ...
