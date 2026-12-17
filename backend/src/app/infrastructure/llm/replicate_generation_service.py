import json
import logging
from collections.abc import AsyncIterator, Sequence
from typing import Any, final

from app.domain.entities.experience import Experience
from app.domain.entities.hotel import Hotel
from app.domain.entities.hotel_addon import HotelAddon
from app.domain.services.generation_interface import GenerationInterface
from app.domain.value_objects.conversation_snapshot import ConversationSnapshot
from app.infrastructure.llm.prompts import (
    ADDON_SYSTEM_PROMPT,
    GREETING_SYSTEM_PROMPT,
    NO_RESULTS_SYSTEM_PROMPT,
    SEARCH_SYSTEM_PROMPT,
    addon_to_context,
    experience_to_context,
    format_history,
    hotels_to_context,
    hotels_with_addons_to_context,
)
from app.infrastructure.llm.replicate_client_protocol import ReplicateClientProtocol

logger = logging.getLogger(__name__)


@final
class ReplicateGenerationService(GenerationInterface):
    """Only the top-N already-selected results go into the prompt — stays within context limits."""

    def __init__(self, client: ReplicateClientProtocol, model: str, max_tokens: int) -> None:
        self._client = client
        self._model = model
        self._max_tokens = max_tokens

    async def stream_search_response(
        self,
        *,
        user_message: str,
        snapshot: ConversationSnapshot,
        experiences: Sequence[Experience],
        nearby_hotels: Sequence[Hotel] = (),
        nearby_hotel_addons: Sequence[HotelAddon] = (),
    ) -> AsyncIterator[str]:
        results_json = json.dumps([experience_to_context(e) for e in experiences])
        system_prompt = SEARCH_SYSTEM_PROMPT.format(
            results_json=results_json,
            nearby_hotels_json=hotels_with_addons_to_context(nearby_hotels, nearby_hotel_addons),
            history_text=format_history(snapshot.history),
        )
        async for token in self._stream(system_prompt=system_prompt, prompt=user_message):
            yield token

    async def stream_addon_recommendation(
        self,
        *,
        user_message: str,
        snapshot: ConversationSnapshot,
        hotel: Hotel,
        addons: Sequence[HotelAddon],
        alternative_hotels: Sequence[Hotel] = (),
    ) -> AsyncIterator[str]:
        addons_json = json.dumps([addon_to_context(a) for a in addons])
        system_prompt = ADDON_SYSTEM_PROMPT.format(
            hotel_name=hotel.name,
            hotel_city=hotel.city,
            known_filters_json=json.dumps(snapshot.known_filters()),
            addons_json=addons_json,
            alternative_hotels_json=hotels_to_context(alternative_hotels),
            history_text=format_history(snapshot.history),
        )
        async for token in self._stream(system_prompt=system_prompt, prompt=user_message):
            yield token

    async def stream_greeting(
        self, *, hotel: Hotel, addons: Sequence[HotelAddon]
    ) -> AsyncIterator[str]:
        addons_json = json.dumps([addon_to_context(a) for a in addons])
        system_prompt = GREETING_SYSTEM_PROMPT.format(
            hotel_name=hotel.name, hotel_city=hotel.city, addons_json=addons_json
        )
        async for token in self._stream(system_prompt=system_prompt, prompt=""):
            yield token

    async def stream_no_results_guidance(
        self,
        *,
        user_message: str,
        snapshot: ConversationSnapshot,
        nearby_hotels: Sequence[Hotel] = (),
        nearby_hotel_addons: Sequence[HotelAddon] = (),
    ) -> AsyncIterator[str]:
        known_filters_json = json.dumps(snapshot.known_filters())
        system_prompt = NO_RESULTS_SYSTEM_PROMPT.format(
            known_filters_json=known_filters_json,
            nearby_hotels_json=hotels_with_addons_to_context(nearby_hotels, nearby_hotel_addons),
            history_text=format_history(snapshot.history),
        )
        async for token in self._stream(system_prompt=system_prompt, prompt=user_message):
            yield token

    async def _stream(self, *, system_prompt: str, prompt: str) -> AsyncIterator[str]:
        # Separate fields, never concatenated — same prompt-injection guard as extraction.
        input_payload: dict[str, Any] = {
            "system_prompt": system_prompt,
            "prompt": prompt,
            "max_tokens": self._max_tokens,
        }
        try:
            stream = await self._client.async_stream(self._model, input=input_payload)
            async for event in stream:
                # Check the explicit event type — `__str__`'s output-only filtering is undocumented.
                event_type = getattr(event, "event", None)
                if event_type is not None and getattr(event_type, "value", None) != "output":
                    continue
                yield str(event)
        except Exception as exc:
            logger.error("generation stream from Replicate failed", exc_info=exc)
            raise
