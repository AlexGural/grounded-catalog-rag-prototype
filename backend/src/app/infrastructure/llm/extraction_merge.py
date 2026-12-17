from decimal import Decimal

from app.application.dto.extracted_query_dto import ExtractedQueryDTO
from app.domain.repositories.city_repository import CityRepository
from app.domain.value_objects.conversation_snapshot import ConversationSnapshot
from app.domain.value_objects.price import Price


async def merge_extracted_dto(
    *,
    session_id: str,
    prior: ConversationSnapshot | None,
    dto: ExtractedQueryDTO,
    city_repository: CityRepository,
) -> ConversationSnapshot:
    """Shared, provider-agnostic: resolves a city and merges the validated DTO into prior state."""
    # An explicit `null` means "clear this" — an omitted key means "keep the prior value".
    cleared_fields = frozenset(
        field for field in dto.model_fields_set if getattr(dto, field) is None
    )

    reference_coordinates = prior.reference_coordinates if prior else None
    if dto.location is not None:
        city = await city_repository.find_by_name(dto.location)
        reference_coordinates = city.coordinates if city else None
    elif "location" in cleared_fields:
        reference_coordinates = None

    base = prior or ConversationSnapshot(session_id=session_id)
    return base.merged_with(
        semantic_query=dto.semantic_query,
        category=dto.category,
        location=dto.location,
        date_from=dto.date_from,
        date_to=dto.date_to,
        max_price=Price(amount=Decimal(str(dto.max_price))) if dto.max_price is not None else None,
        reference_coordinates=reference_coordinates,
        max_distance_km=dto.max_distance_km,
        party_type=dto.party_type,
        cleared_fields=cleared_fields,
    )
