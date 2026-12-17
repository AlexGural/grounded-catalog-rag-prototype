import json
from pathlib import Path
from typing import final

from app.domain.entities.city import City
from app.domain.value_objects.coordinates import Coordinates

_CITIES_FILE = Path(__file__).resolve().parent.parent / "db" / "seed" / "cities.json"


@final
class SeedCityRepository:
    """Answers city lookups from the seed JSON, so the extraction eval needs no database.

    Same matching rule as `SqlAlchemyCityRepository` (trimmed, case-insensitive, exact),
    and the same cities, because the DB is seeded from this very file.
    """

    def __init__(self, cities_file: Path = _CITIES_FILE) -> None:
        rows: list[dict[str, str | float]] = json.loads(cities_file.read_text())
        self._cities = {
            str(row["name"]).lower(): City(
                id=index,
                name=str(row["name"]),
                coordinates=Coordinates(
                    latitude=float(row["latitude"]),
                    longitude=float(row["longitude"]),
                ),
            )
            for index, row in enumerate(rows, start=1)
        }

    async def find_by_name(self, name: str) -> City | None:
        return self._cities.get(name.strip().lower())
