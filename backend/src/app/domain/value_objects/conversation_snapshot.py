from dataclasses import dataclass, replace
from datetime import date
from typing import TypeVar, final

from app.domain.value_objects.category import Category
from app.domain.value_objects.coordinates import Coordinates
from app.domain.value_objects.party_type import PartyType
from app.domain.value_objects.price import Price

_T = TypeVar("_T")


@final
@dataclass(frozen=True)
class ConversationSnapshot:
    """Accumulated, validated state of a multi-turn conversation."""

    session_id: str
    semantic_query: str | None = None
    category: Category | None = None
    location: str | None = None
    date_from: date | None = None
    date_to: date | None = None
    max_price: Price | None = None
    reference_coordinates: Coordinates | None = None
    max_distance_km: float | None = None
    party_type: PartyType | None = None
    history: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not self.session_id:
            raise ValueError("session_id must not be empty")
        if self.max_distance_km is not None and self.max_distance_km <= 0:
            raise ValueError(f"max_distance_km must be positive, got {self.max_distance_km}")
        if (
            self.date_from is not None
            and self.date_to is not None
            and self.date_from > self.date_to
        ):
            raise ValueError(
                f"date_from ({self.date_from}) must not be after date_to ({self.date_to})"
            )

    @property
    def has_semantic_intent(self) -> bool:
        """A real vibe/category/party-type signal, vs. a bare proximity ask like "near X"."""
        return (
            self.category is not None
            or self.party_type is not None
            or self.semantic_query is not None
        )

    def known_filters(self) -> dict[str, str]:
        """Currently-set fields as plain strings, for LLM prompt context — never structured data."""
        payload = {
            "semantic_query": self.semantic_query,
            "category": self.category.value if self.category else None,
            "location": self.location,
            "date_from": self.date_from.isoformat() if self.date_from else None,
            "date_to": self.date_to.isoformat() if self.date_to else None,
            "max_distance_km": str(self.max_distance_km) if self.max_distance_km else None,
            "max_price": str(self.max_price.amount) if self.max_price else None,
            "party_type": self.party_type.value if self.party_type else None,
        }
        return {k: v for k, v in payload.items() if v is not None}

    def with_reply(
        self, *, user_message: str, assistant_reply: str, max_history_turns: int
    ) -> "ConversationSnapshot":
        """Records a completed turn, trimmed to `max_history_turns` — only after a real success."""
        turn = (f"User: {user_message}", f"Assistant: {assistant_reply}")
        trimmed = (self.history + turn)[-(max_history_turns * 2) :]
        return replace(self, history=trimmed)

    def effective_query(self, fallback: str) -> str:
        """Semantic query, else a party-type hint, else the raw message — for embedding."""
        if self.semantic_query:
            return self.semantic_query
        if self.party_type:
            return self.party_type.query_hint
        return fallback

    def merged_with(
        self,
        *,
        semantic_query: str | None,
        category: Category | None,
        location: str | None,
        date_from: date | None,
        date_to: date | None,
        max_price: Price | None,
        reference_coordinates: Coordinates | None,
        max_distance_km: float | None,
        party_type: PartyType | None,
        cleared_fields: frozenset[str] = frozenset(),
    ) -> "ConversationSnapshot":
        """This turn's value wins; unmentioned keeps prior; `cleared_fields` resets to None."""

        def resolve(field: str, new_value: _T | None, prior_value: _T | None) -> _T | None:
            if field in cleared_fields:
                return None
            return new_value if new_value is not None else prior_value

        return ConversationSnapshot(
            session_id=self.session_id,
            semantic_query=resolve("semantic_query", semantic_query, self.semantic_query),
            category=resolve("category", category, self.category),
            location=resolve("location", location, self.location),
            date_from=resolve("date_from", date_from, self.date_from),
            date_to=resolve("date_to", date_to, self.date_to),
            max_price=resolve("max_price", max_price, self.max_price),
            reference_coordinates=reference_coordinates,
            max_distance_km=resolve("max_distance_km", max_distance_km, self.max_distance_km),
            party_type=resolve("party_type", party_type, self.party_type),
            history=self.history,
        )
