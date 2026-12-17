from typing import Protocol


class EmbeddingInterface(Protocol):
    async def embed(self, text: str) -> list[float]: ...
