from typing import Protocol

from app.domain.value_objects.conversation_snapshot import ConversationSnapshot


class StructuredExtractionInterface(Protocol):
    async def extract(
        self,
        *,
        session_id: str,
        user_message: str,
        prior_snapshot: ConversationSnapshot | None,
    ) -> ConversationSnapshot:
        """Merge `user_message` into `prior_snapshot`; raises `InvalidLLMOutputError`
        on schema-invalid model output instead of returning a partial snapshot."""
        ...
