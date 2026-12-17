from scripts.seed_data_factory import generate_addons, generate_hotels

_CITIES = [f"City{i}" for i in range(76)]  # roughly the real catalog's city count
_TEMPLATES = [
    {"name": f"{{city}} Style{i}", "description": f"A Style{i} hotel in {{city}}."}
    for i in range(12)
]


def test_every_template_is_actually_used_at_realistic_catalog_size() -> None:
    """Regression test: a nested `i // len(city_names) % len(templates)`
    cycle only ever reached template index 1 at 100 hotels / 76 cities —
    10 of 12 naming/description styles were silently never generated,
    which meant a semantic hotel search had no real thematic variety to
    find (every hotel read as one of two generic templates).
    """
    hotels = generate_hotels(city_names=_CITIES, name_templates=_TEMPLATES, count=100)

    used_template_indices = {
        i
        for i in range(len(_TEMPLATES))
        if any(f"Style{i}" in hotel.description for hotel in hotels)
    }

    assert used_template_indices == set(range(len(_TEMPLATES)))


def test_every_city_appears_at_least_once() -> None:
    hotels = generate_hotels(city_names=_CITIES, name_templates=_TEMPLATES, count=100)

    assert {hotel.city for hotel in hotels} == set(_CITIES)


def test_generation_is_deterministic() -> None:
    first = generate_hotels(city_names=_CITIES, name_templates=_TEMPLATES, count=100)
    second = generate_hotels(city_names=_CITIES, name_templates=_TEMPLATES, count=100)

    assert first == second


_ADDON_TEMPLATES = (
    [
        {"name": f"Romantic{i}", "description": "Relax", "price": "50.00", "party_type": "romantic"}
        for i in range(8)
    ]
    + [
        {"name": f"Family{i}", "description": "Fun", "price": "20.00", "party_type": "family"}
        for i in range(8)
    ]
    + [
        {"name": f"Business{i}", "description": "Work", "price": "10.00", "party_type": "business"}
        for i in range(8)
    ]
)


def test_generate_addons_gives_every_hotel_three_of_each_party_type() -> None:
    hotels = generate_hotels(city_names=_CITIES, name_templates=_TEMPLATES, count=5)

    addons = generate_addons(hotels, _ADDON_TEMPLATES)

    assert len(addons) == len(hotels) * 9
    for hotel in hotels:
        names = [a.name for a in addons if a.hotel_name == hotel.name]
        assert len(names) == 9
        romantic = [n for n in names if n.startswith("Romantic")]
        family = [n for n in names if n.startswith("Family")]
        business = [n for n in names if n.startswith("Business")]
        assert len(romantic) == len(set(romantic)) == 3
        assert len(family) == len(set(family)) == 3
        assert len(business) == len(set(business)) == 3


def test_generate_addons_varies_the_selection_across_hotels() -> None:
    hotels = generate_hotels(city_names=_CITIES, name_templates=_TEMPLATES, count=5)

    addons = generate_addons(hotels, _ADDON_TEMPLATES)

    romantic_picks_per_hotel = {
        hotel.name: frozenset(
            a.name for a in addons if a.hotel_name == hotel.name and a.name.startswith("Romantic")
        )
        for hotel in hotels
    }
    assert len(set(romantic_picks_per_hotel.values())) > 1
