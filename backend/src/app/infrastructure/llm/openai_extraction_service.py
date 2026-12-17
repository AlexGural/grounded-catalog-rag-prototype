import json
import logging
from collections.abc import Callable
from datetime import date
from typing import final

from pydantic import ValidationError

from app.application.dto.extracted_query_dto import ExtractedQueryDTO
from app.domain.exceptions.invalid_llm_output_error import InvalidLLMOutputError
from app.domain.exceptions.llm_unavailable_error import LLMUnavailableError
from app.domain.repositories.city_repository import CityRepository
from app.domain.services.structured_extraction_interface import StructuredExtractionInterface
from app.domain.value_objects.conversation_snapshot import ConversationSnapshot
from app.infrastructure.llm.extraction_merge import merge_extracted_dto
from app.infrastructure.llm.openai_client_protocol import OpenAIClientProtocol
from app.infrastructure.llm.prompts import build_extraction_system_prompt

logger = logging.getLogger(__name__)


@final
class OpenAIExtractionService(StructuredExtractionInterface):
    """System vs user roles kept separate against prompt injection; uses native JSON mode."""

    def __init__(
        self,
        client: OpenAIClientProtocol,
        model: str,
        city_repository: CityRepository,
        today: Callable[[], date],
    ) -> None:
        self._client = client
        self._model = model
        self._city_repository = city_repository
        # Injected, not `date.today()` inline: the eval pins it to the date its labels assume.
        self._today = today

    async def extract(
        self,
        *,
        session_id: str,
        user_message: str,
        prior_snapshot: ConversationSnapshot | None,
    ) -> ConversationSnapshot:
        system_prompt = build_extraction_system_prompt(prior_snapshot, self._today())

        try:
            raw_text = await self._client.complete(
                model=self._model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_message},
                ],
                temperature=0.0,
                max_tokens=300,
                json_mode=True,
            )
            payload = json.loads(raw_text)
            dto = ExtractedQueryDTO.model_validate(payload)
        except (json.JSONDecodeError, ValidationError) as exc:
            logger.warning("extraction output failed schema validation", exc_info=exc)
            raise InvalidLLMOutputError(f"schema-invalid output: {exc}") from exc
        except Exception as exc:
            # Degrades like bad output, but a different failure class — logged higher.
            logger.error("extraction call to OpenAI failed", exc_info=exc)
            raise LLMUnavailableError(f"extraction call failed: {exc}") from exc

        return await merge_extracted_dto(
            session_id=session_id,
            prior=prior_snapshot,
            dto=dto,
            city_repository=self._city_repository,
        )
