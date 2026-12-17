from datetime import date
from typing import final

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.domain.value_objects.category import Category
from app.domain.value_objects.party_type import PartyType


@final
class ExtractedQueryDTO(BaseModel):
    """Validates raw LLM output before trust — forbids extra keys, bounds every field."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    semantic_query: str | None = Field(default=None, max_length=200)
    category: Category | None = None
    location: str | None = Field(default=None, max_length=100)
    date_from: date | None = None
    date_to: date | None = None
    max_distance_km: float | None = Field(default=None, gt=0, le=2000)
    max_price: float | None = Field(default=None, ge=0, le=100_000)
    party_type: PartyType | None = None

    @field_validator("max_distance_km", mode="before")
    @classmethod
    def _treat_non_positive_distance_as_unspecified(cls, value: object) -> object:
        # A vague "near" sometimes comes back as 0 — normalize instead of failing the whole payload.
        if isinstance(value, int | float) and value <= 0:
            return None
        return value

    @model_validator(mode="after")
    def _check_date_order(self) -> "ExtractedQueryDTO":
        if (
            self.date_from is not None
            and self.date_to is not None
            and self.date_from > self.date_to
        ):
            raise ValueError("date_from must not be after date_to")
        return self
