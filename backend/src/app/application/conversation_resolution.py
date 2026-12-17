from app.domain.exceptions.invalid_llm_output_error import InvalidLLMOutputError
from app.domain.repositories.conversation_repository import ConversationRepository
from app.domain.services.structured_extraction_interface import StructuredExtractionInterface
from app.domain.value_objects.conversation_snapshot import ConversationSnapshot


async def resolve_snapshot(
    *,
    conversation_repository: ConversationRepository,
    extraction_service: StructuredExtractionInterface,
    session_id: str,
    message: str,
) -> ConversationSnapshot | None:
    """Merges this turn into prior state; returns None on invalid LLM output, not a raise."""
    prior_snapshot = await conversation_repository.get(session_id)
    try:
        return await extraction_service.extract(
            session_id=session_id, user_message=message, prior_snapshot=prior_snapshot
        )
    except InvalidLLMOutputError:
        return None
