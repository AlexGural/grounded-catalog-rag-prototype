from datetime import date
from typing import Literal, Self, final

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.domain.value_objects.category import Category
from app.domain.value_objects.party_type import PartyType
from evals.conversation_turn import ConversationTurn

ScoredField = Literal[
    "semantic_query",
    "category",
    "location",
    "date_from",
    "date_to",
    "max_price",
    "max_distance_km",
    "party_type",
]

SCORED_FIELDS: tuple[ScoredField, ...] = (
    "semantic_query",
    "category",
    "location",
    "date_from",
    "date_to",
    "max_price",
    "max_distance_km",
    "party_type",
)


@final
class ExtractionCase(BaseModel):
    """One labelled conversation and the filter state it should end in.

    Every field in `SCORED_FIELDS` is scored, and one left out of the case is expected
    to be None: a filter the user never asked for is an error, not a harmless extra.
    `ignore_fields` lists the fields where more than one answer is acceptable.
    `semantic_query` is free text, so it is checked by keyword: the extracted query must
    contain at least one of the given keywords (case-insensitive); None means it must be empty.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str = Field(min_length=1)
    tags: tuple[str, ...] = Field(min_length=1)
    turns: tuple[ConversationTurn, ...] = Field(min_length=1)
    note: str | None = None

    semantic_query: tuple[str, ...] | None = None
    category: Category | None = None
    location: str | None = None
    date_from: date | None = None
    date_to: date | None = None
    max_price: float | None = None
    max_distance_km: float | None = None
    party_type: PartyType | None = None

    ignore_fields: frozenset[ScoredField] = frozenset()
    # A guardrail case: the schema rejecting the output is a correct outcome, not a failure.
    accept_invalid_output: bool = False

    @model_validator(mode="after")
    def _every_turn_but_the_last_has_a_reply(self) -> Self:
        # In production every recorded turn carries the assistant's reply; the history
        # the extractor sees must look the same here, or the eval measures a different prompt.
        if any(turn.assistant is None for turn in self.turns[:-1]):
            raise ValueError(f"{self.id}: every turn except the last needs an assistant reply")
        if self.turns[-1].assistant is not None:
            raise ValueError(f"{self.id}: the last turn is the one being scored, no reply")
        return self
