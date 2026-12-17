from decimal import Decimal
from typing import final

from pydantic import BaseModel, ConfigDict


@final
class AddonSummaryDTO(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: int
    name: str
    description: str
    price: Decimal
    currency: str
