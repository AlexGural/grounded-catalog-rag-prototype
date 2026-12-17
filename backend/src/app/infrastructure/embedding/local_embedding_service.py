import asyncio
from typing import final

from sentence_transformers import SentenceTransformer

from app.domain.services.embedding_interface import EmbeddingInterface


@final
class LocalEmbeddingService(EmbeddingInterface):
    """Runs in-process, CPU-bound — offloaded via `asyncio.to_thread` to free the event loop."""

    def __init__(self, model_name: str) -> None:
        self._model = SentenceTransformer(model_name)

    async def embed(self, text: str) -> list[float]:
        return await asyncio.to_thread(self._embed_sync, text)

    def _embed_sync(self, text: str) -> list[float]:
        vector = self._model.encode(text, normalize_embeddings=True)
        result: list[float] = vector.tolist()
        return result
