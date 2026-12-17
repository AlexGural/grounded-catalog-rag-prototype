from sqlalchemy import ColumnElement, func

from app.domain.value_objects.coordinates import Coordinates
from app.infrastructure.db.models.city_model import CityModel

_EARTH_RADIUS_KM = 6371.0


def haversine_km(reference: Coordinates) -> ColumnElement[float]:
    """Great-circle distance from `reference` to the joined `cities` row, as a SQL
    expression — usable both as a `WHERE` filter and as an `ORDER BY` key.

    Mirrors `Coordinates.distance_km` (same earth radius) so Python-side and
    SQL-side distances agree. Any query using this must join `CityModel`.
    """

    lat_rad = func.radians(CityModel.latitude)
    lon_rad = func.radians(CityModel.longitude)
    ref_lat_rad = func.radians(reference.latitude)
    ref_lon_rad = func.radians(reference.longitude)
    central_angle = func.acos(
        func.least(
            1.0,
            func.greatest(
                -1.0,
                func.sin(ref_lat_rad) * func.sin(lat_rad)
                + func.cos(ref_lat_rad) * func.cos(lat_rad) * func.cos(ref_lon_rad - lon_rad),
            ),
        )
    )

    return _EARTH_RADIUS_KM * central_angle
