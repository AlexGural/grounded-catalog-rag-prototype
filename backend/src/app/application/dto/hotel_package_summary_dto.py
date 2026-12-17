from typing import final

from pydantic import BaseModel, ConfigDict

from app.application.dto.addon_summary_dto import AddonSummaryDTO
from app.application.dto.hotel_summary_dto import HotelSummaryDTO


@final
class HotelPackageSummaryDTO(BaseModel):
    """A hotel with its add-ons for a "package" card, attached to the experience it's nearest to."""

    model_config = ConfigDict(frozen=True)

    # None only for the zero-results fallback, with no experience to anchor "nearby" on.
    experience_id: int | None
    hotel: HotelSummaryDTO
    addons: list[AddonSummaryDTO]
