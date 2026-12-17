from datetime import date
from decimal import Decimal
from typing import final

from pydantic import BaseModel, ConfigDict


@final
class ExperienceSummaryDTO(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: int
    title: str
    category: str
    city: str
    venue: str
    date_from: date
    date_to: date
    price_from: Decimal
    currency: str
    distance_km: float | None = None
