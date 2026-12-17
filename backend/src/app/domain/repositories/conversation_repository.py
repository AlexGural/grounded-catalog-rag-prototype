from typing import Protocol

from app.domain.value_objects.conversation_snapshot import ConversationSnapshot


class ConversationRepository(Protocol):
    async def get(self, session_id: str) -> ConversationSnapshot | None: ...
    async def save(self, snapshot: ConversationSnapshot) -> None: ...
