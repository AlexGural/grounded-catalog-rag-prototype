import json
import logging
from collections.abc import AsyncIterator, Callable, Iterable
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
from app.infrastructure.llm.prompts import build_extraction_system_prompt
from app.infrastructure.llm.replicate_client_protocol import ReplicateClientProtocol

logger = logging.getLogger(__name__)


@final
class ReplicateExtractionService(StructuredExtractionInterface):
    """`system_prompt` vs `prompt` kept as separate API fields against prompt injection."""

    def __init__(
        self,
        client: ReplicateClientProtocol,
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
            raw_output = await self._client.async_run(
                self._model,
                input={
                    "system_prompt": system_prompt,
                    "prompt": user_message,
                    "max_tokens": 300,
                    "temperature": 0.01,  # some Replicate model schemas reject an exact 0.0 (422)
                },
            )
            raw_text = await _coerce_to_text(raw_output)
            payload = json.loads(_strip_code_fence(raw_text))
            dto = ExtractedQueryDTO.model_validate(payload)
        except (json.JSONDecodeError, ValidationError) as exc:
            logger.warning("extraction output failed schema validation", exc_info=exc)
            raise InvalidLLMOutputError(f"schema-invalid output: {exc}") from exc
        except Exception as exc:
            # Degrades like bad output, but a different failure class — logged higher.
            logger.error("extraction call to Replicate failed", exc_info=exc)
            raise LLMUnavailableError(f"extraction call failed: {exc}") from exc

        return await merge_extracted_dto(
            session_id=session_id,
            prior=prior_snapshot,
            dto=dto,
            city_repository=self._city_repository,
        )


async def _coerce_to_text(output: object) -> str:
    """`async_run` can return a plain value or an async iterator of chunks — handle both."""
    if isinstance(output, str):
        return output
    if isinstance(output, AsyncIterator):
        return "".join([str(chunk) async for chunk in output])
    if isinstance(output, Iterable):
        return "".join(str(chunk) for chunk in output)
    return str(output)


def _strip_code_fence(text: str) -> str:
    stripped = text.strip()
    if stripped.startswith("```"):
        stripped = stripped.strip("`")
        if stripped.startswith("json"):
            stripped = stripped[len("json") :]
    return stripped.strip()
