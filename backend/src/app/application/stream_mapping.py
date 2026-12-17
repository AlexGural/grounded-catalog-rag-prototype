import json
from collections.abc import Sequence

from app.application.dto.addon_summary_dto import AddonSummaryDTO
from app.application.dto.experience_summary_dto import ExperienceSummaryDTO
from app.application.dto.hotel_package_summary_dto import HotelPackageSummaryDTO
from app.application.dto.hotel_summary_dto import HotelSummaryDTO
from app.application.dto.stream_chunk import StreamChunk
from app.domain.entities.experience import Experience
from app.domain.entities.hotel import Hotel
from app.domain.entities.hotel_addon import HotelAddon
from app.domain.value_objects.conversation_snapshot import ConversationSnapshot


def to_addon_summary(addon: HotelAddon) -> AddonSummaryDTO:
    return AddonSummaryDTO(
        id=addon.id,
        name=addon.name,
        description=addon.description,
        price=addon.price.amount,
        currency=addon.price.currency,
    )


def addons_chunk(addons: Sequence[HotelAddon]) -> StreamChunk:
    summaries = [to_addon_summary(a).model_dump(mode="json") for a in addons]
    return StreamChunk(event="addons", data=json.dumps(summaries))


def to_experience_summary(
    experience: Experience, snapshot: ConversationSnapshot
) -> ExperienceSummaryDTO:
    distance_km = None
    if snapshot.reference_coordinates is not None:
        distance_km = round(experience.coordinates.distance_km(snapshot.reference_coordinates), 1)
    return ExperienceSummaryDTO(
        id=experience.id,
        title=experience.title,
        category=experience.category.value,
        city=experience.city,
        venue=experience.venue,
        date_from=experience.date_range.date_from,
        date_to=experience.date_range.date_to,
        price_from=experience.price_from.amount,
        currency=experience.price_from.currency,
        distance_km=distance_km,
    )


def results_chunk(experiences: Sequence[Experience], snapshot: ConversationSnapshot) -> StreamChunk:
    summaries = [to_experience_summary(e, snapshot).model_dump(mode="json") for e in experiences]
    return StreamChunk(event="results", data=json.dumps(summaries))


def to_hotel_package_summaries(
    hotels: Sequence[Hotel], addons: Sequence[HotelAddon], *, experience_id: int | None
) -> list[HotelPackageSummaryDTO]:
    addons_by_hotel: dict[int, list[HotelAddon]] = {}
    for addon in addons:
        addons_by_hotel.setdefault(addon.hotel_id, []).append(addon)

    return [
        HotelPackageSummaryDTO(
            experience_id=experience_id,
            hotel=HotelSummaryDTO(id=hotel.id, name=hotel.name, city=hotel.city),
            addons=[to_addon_summary(a) for a in addons_by_hotel.get(hotel.id, [])],
        )
        for hotel in hotels
    ]


def hotel_packages_chunk(summaries: Sequence[HotelPackageSummaryDTO]) -> StreamChunk:
    payload = [pkg.model_dump(mode="json") for pkg in summaries]
    return StreamChunk(event="hotel_packages", data=json.dumps(payload))
