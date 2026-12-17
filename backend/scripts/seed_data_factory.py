from dataclasses import dataclass
from decimal import Decimal

_PRICE_JITTER_STEP = Decimal("3.00")
_ADDONS_PER_PARTY_TYPE = 3


@dataclass(frozen=True)
class GeneratedHotel:
    name: str
    city: str
    description: str


@dataclass(frozen=True)
class GeneratedAddon:
    hotel_name: str
    name: str
    description: str
    price: Decimal


def generate_hotels(
    city_names: list[str], name_templates: list[dict[str, str]], count: int
) -> list[GeneratedHotel]:
    if not city_names or not name_templates:
        raise ValueError("city_names and name_templates must both be non-empty")

    hotels = []
    for i in range(count):
        city = city_names[i % len(city_names)]
        template = name_templates[i % len(name_templates)]
        hotels.append(
            GeneratedHotel(
                name=template["name"].format(city=city),
                city=city,
                description=template["description"].format(city=city),
            )
        )
    return hotels


def generate_addons(
    hotels: list[GeneratedHotel], addon_templates: list[dict[str, str]]
) -> list[GeneratedAddon]:
    by_party_type: dict[str, list[dict[str, str]]] = {}
    for template in addon_templates:
        by_party_type.setdefault(template["party_type"], []).append(template)

    addons = []
    for i, hotel in enumerate(hotels):
        price_jitter = _PRICE_JITTER_STEP * (i % 4)
        for group in by_party_type.values():
            start = i % len(group)
            picks = [group[(start + k) % len(group)] for k in range(_ADDONS_PER_PARTY_TYPE)]
            for template in picks:
                addons.append(
                    GeneratedAddon(
                        hotel_name=hotel.name,
                        name=template["name"],
                        description=template["description"],
                        price=Decimal(template["price"]) + price_jitter,
                    )
                )
    return addons
