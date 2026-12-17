from app.domain.entities.city import City
from app.domain.value_objects.coordinates import Coordinates

DORTMUND = City(id=1, name="Dortmund", coordinates=Coordinates(latitude=51.5136, longitude=7.4653))


class FakeCityRepository:
    def __init__(self, cities: list[City] | None = None) -> None:
        self._cities = {city.name.lower(): city for city in (cities or [DORTMUND])}

    async def find_by_name(self, name: str) -> City | None:
        return self._cities.get(name.strip().lower())
