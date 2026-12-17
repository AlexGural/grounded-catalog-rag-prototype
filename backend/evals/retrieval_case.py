from datetime import date
from typing import Self, final

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.domain.value_objects.category import Category
from app.domain.value_objects.party_type import PartyType


@final
class RetrievalCase(BaseModel):
    """Gold filters in, expected experiences out: scores retrieval on its own.

    The filters are written by hand, as if extraction had been perfect, so a miss here
    is a retrieval problem (embedding, threshold, SQL filters), never an extraction one.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str = Field(min_length=1)
    tags: tuple[str, ...] = Field(min_length=1)
    note: str | None = None

    # The raw user text: embedded when no semantic signal is known, as in production.
    message: str = Field(min_length=1)
    semantic_query: str | None = None
    category: Category | None = None
    location: str | None = None
    date_from: date | None = None
    date_to: date | None = None
    max_price: float | None = None
    max_distance_km: float | None = None
    party_type: PartyType | None = None

    # Titles that count as a correct answer; empty means nothing should come back.
    relevant: frozenset[str] = frozenset()

    @model_validator(mode="after")
    def _negative_cases_are_explicit(self) -> Self:
        if not self.relevant and "negative" not in self.tags:
            raise ValueError(f"{self.id}: no relevant titles, so tag it 'negative'")
        return self
