from collections.abc import AsyncIterator, Sequence
from typing import Protocol

from app.domain.entities.experience import Experience
from app.domain.entities.hotel import Hotel
from app.domain.entities.hotel_addon import HotelAddon
from app.domain.value_objects.conversation_snapshot import ConversationSnapshot


class GenerationInterface(Protocol):
    def stream_search_response(
        self,
        *,
        user_message: str,
        snapshot: ConversationSnapshot,
        experiences: Sequence[Experience],
        nearby_hotels: Sequence[Hotel] = (),
        nearby_hotel_addons: Sequence[HotelAddon] = (),
    ) -> AsyncIterator[str]: ...

    def stream_addon_recommendation(
        self,
        *,
        user_message: str,
        snapshot: ConversationSnapshot,
        hotel: Hotel,
        addons: Sequence[HotelAddon],
        alternative_hotels: Sequence[Hotel] = (),
    ) -> AsyncIterator[str]: ...

    def stream_greeting(
        self, *, hotel: Hotel, addons: Sequence[HotelAddon]
    ) -> AsyncIterator[str]: ...

    def stream_no_results_guidance(
        self,
        *,
        user_message: str,
        snapshot: ConversationSnapshot,
        nearby_hotels: Sequence[Hotel] = (),
        nearby_hotel_addons: Sequence[HotelAddon] = (),
    ) -> AsyncIterator[str]: ...
