"""Fake Protocol implementations for application-layer unit tests — zero
DB/FastAPI dependency, so these tests stay fast and isolated.
"""

from collections.abc import AsyncIterator, Sequence
from datetime import date

from app.domain.entities.experience import Experience
from app.domain.entities.hotel import Hotel
from app.domain.entities.hotel_addon import HotelAddon
from app.domain.exceptions.invalid_llm_output_error import InvalidLLMOutputError
from app.domain.value_objects.category import Category
from app.domain.value_objects.conversation_snapshot import ConversationSnapshot
from app.domain.value_objects.coordinates import Coordinates
from app.domain.value_objects.price import Price


class FakeExperienceRepository:
    def __init__(self, results: list[Experience] | None = None) -> None:
        self.results = results or []
        self.last_call: dict[str, object] | None = None

    async def search(
        self,
        *,
        semantic_embedding: list[float],
        category: Category | None,
        location: str | None,
        date_from: date | None,
        date_to: date | None,
        max_price: Price | None,
        reference_coordinates: Coordinates | None,
        max_distance_km: float | None,
        has_semantic_intent: bool,
        limit: int,
    ) -> list[Experience]:
        self.last_call = {
            "semantic_embedding": semantic_embedding,
            "category": category,
            "location": location,
            "date_from": date_from,
            "date_to": date_to,
            "max_price": max_price,
            "reference_coordinates": reference_coordinates,
            "max_distance_km": max_distance_km,
            "has_semantic_intent": has_semantic_intent,
            "limit": limit,
        }
        return self.results


class FakeHotelRepository:
    def __init__(
        self, hotels: dict[int, Hotel] | None = None, vibe_results: list[Hotel] | None = None
    ) -> None:
        self.hotels = hotels or {}
        self.vibe_results = vibe_results or []
        self.search_by_vibe_calls: list[dict[str, object]] = []
        self.nearest_to_calls: list[dict[str, object]] = []
        self.list_all_calls = 0

    async def get_by_id(self, hotel_id: int) -> Hotel | None:
        return self.hotels.get(hotel_id)

    async def list_all(self) -> list[Hotel]:
        self.list_all_calls += 1
        return list(self.hotels.values())

    async def nearest_to(self, *, reference: Coordinates, limit: int) -> list[Hotel]:
        self.nearest_to_calls.append({"reference": reference, "limit": limit})
        by_distance = sorted(
            self.hotels.values(), key=lambda hotel: hotel.coordinates.distance_km(reference)
        )
        return by_distance[:limit]

    async def search_by_vibe(
        self, *, semantic_embedding: list[float], exclude_hotel_id: int | None, limit: int
    ) -> list[Hotel]:
        self.search_by_vibe_calls.append(
            {
                "semantic_embedding": semantic_embedding,
                "exclude_hotel_id": exclude_hotel_id,
                "limit": limit,
            }
        )
        return self.vibe_results


class FakeAddonRepository:
    def __init__(
        self,
        search_results: list[HotelAddon] | None = None,
        top_results: list[HotelAddon] | None = None,
    ) -> None:
        self.search_results = search_results or []
        self.top_results = top_results or []
        self.search_calls: list[dict[str, object]] = []
        self.batched_search_calls: list[dict[str, object]] = []
        self.top_calls: list[dict[str, object]] = []

    async def search_for_hotel(
        self, *, hotel_id: int, semantic_embedding: list[float], limit: int
    ) -> list[HotelAddon]:
        self.search_calls.append(
            {"hotel_id": hotel_id, "semantic_embedding": semantic_embedding, "limit": limit}
        )
        return self.search_results

    async def search_for_hotels(
        self,
        *,
        hotel_ids: Sequence[int],
        semantic_embedding: list[float],
        limit_per_hotel: int,
    ) -> list[HotelAddon]:
        self.batched_search_calls.append(
            {
                "hotel_ids": list(hotel_ids),
                "semantic_embedding": semantic_embedding,
                "limit_per_hotel": limit_per_hotel,
            }
        )
        # Scoped like the real query: an add-on only comes back for a requested hotel.
        return [addon for addon in self.search_results if addon.hotel_id in set(hotel_ids)]

    async def top_for_hotel(self, *, hotel_id: int, limit: int) -> list[HotelAddon]:
        self.top_calls.append({"hotel_id": hotel_id, "limit": limit})
        return self.top_results


class FakeConversationRepository:
    def __init__(self) -> None:
        self._snapshots: dict[str, ConversationSnapshot] = {}
        self.save_calls: list[ConversationSnapshot] = []

    async def get(self, session_id: str) -> ConversationSnapshot | None:
        return self._snapshots.get(session_id)

    async def save(self, snapshot: ConversationSnapshot) -> None:
        self._snapshots[snapshot.session_id] = snapshot
        self.save_calls.append(snapshot)


class FakeEmbeddingService:
    def __init__(self, vector: list[float] | None = None) -> None:
        self.vector = vector or [0.1, 0.2, 0.3]
        self.embedded_texts: list[str] = []

    async def embed(self, text: str) -> list[float]:
        self.embedded_texts.append(text)
        return self.vector


class FakeExtractionService:
    def __init__(
        self, snapshot_to_return: ConversationSnapshot | None = None, should_raise: bool = False
    ) -> None:
        self.snapshot_to_return = snapshot_to_return
        self.should_raise = should_raise
        self.calls: list[dict[str, object]] = []

    async def extract(
        self,
        *,
        session_id: str,
        user_message: str,
        prior_snapshot: ConversationSnapshot | None,
    ) -> ConversationSnapshot:
        self.calls.append(
            {
                "session_id": session_id,
                "user_message": user_message,
                "prior_snapshot": prior_snapshot,
            }
        )
        if self.should_raise:
            raise InvalidLLMOutputError("simulated invalid LLM output")
        assert self.snapshot_to_return is not None
        return self.snapshot_to_return


class FakeGenerationService:
    def __init__(
        self, tokens: Sequence[str] = ("hello", " world"), fail_after: int | None = None
    ) -> None:
        self.tokens = tokens
        self.fail_after = fail_after
        self.search_calls: list[dict[str, object]] = []
        self.addon_calls: list[dict[str, object]] = []
        self.greeting_calls: list[dict[str, object]] = []
        self.no_results_calls: list[dict[str, object]] = []

    async def _emit(self) -> AsyncIterator[str]:
        for i, token in enumerate(self.tokens):
            if self.fail_after is not None and i >= self.fail_after:
                raise ConnectionError("simulated Replicate outage")
            yield token

    async def stream_search_response(
        self,
        *,
        user_message: str,
        snapshot: ConversationSnapshot,
        experiences: Sequence[Experience],
        nearby_hotels: Sequence[Hotel] = (),
        nearby_hotel_addons: Sequence[HotelAddon] = (),
    ) -> AsyncIterator[str]:
        self.search_calls.append(
            {
                "user_message": user_message,
                "snapshot": snapshot,
                "experiences": experiences,
                "nearby_hotels": nearby_hotels,
                "nearby_hotel_addons": nearby_hotel_addons,
            }
        )
        async for token in self._emit():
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
        self.addon_calls.append(
            {
                "user_message": user_message,
                "snapshot": snapshot,
                "hotel": hotel,
                "addons": addons,
                "alternative_hotels": alternative_hotels,
            }
        )
        async for token in self._emit():
            yield token

    async def stream_greeting(
        self, *, hotel: Hotel, addons: Sequence[HotelAddon]
    ) -> AsyncIterator[str]:
        self.greeting_calls.append({"hotel": hotel, "addons": addons})
        async for token in self._emit():
            yield token

    async def stream_no_results_guidance(
        self,
        *,
        user_message: str,
        snapshot: ConversationSnapshot,
        nearby_hotels: Sequence[Hotel] = (),
        nearby_hotel_addons: Sequence[HotelAddon] = (),
    ) -> AsyncIterator[str]:
        self.no_results_calls.append(
            {
                "user_message": user_message,
                "snapshot": snapshot,
                "nearby_hotels": nearby_hotels,
                "nearby_hotel_addons": nearby_hotel_addons,
            }
        )
        async for token in self._emit():
            yield token
