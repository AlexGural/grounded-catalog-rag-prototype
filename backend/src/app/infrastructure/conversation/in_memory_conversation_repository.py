import asyncio
from typing import final

from app.domain.repositories.conversation_repository import ConversationRepository
from app.domain.value_objects.conversation_snapshot import ConversationSnapshot


@final
class InMemoryConversationRepository(ConversationRepository):
    """Process-local, dict-backed — swap for Redis/DB behind the same Protocol if that changes."""

    def __init__(self) -> None:
        self._snapshots: dict[str, ConversationSnapshot] = {}
        self._lock = asyncio.Lock()

    async def get(self, session_id: str) -> ConversationSnapshot | None:
        async with self._lock:
            return self._snapshots.get(session_id)

    async def save(self, snapshot: ConversationSnapshot) -> None:
        async with self._lock:
            self._snapshots[snapshot.session_id] = snapshot
