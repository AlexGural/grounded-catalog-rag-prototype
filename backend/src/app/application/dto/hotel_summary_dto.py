from typing import final

from pydantic import BaseModel, ConfigDict


@final
class HotelSummaryDTO(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: int
    name: str
    city: str
