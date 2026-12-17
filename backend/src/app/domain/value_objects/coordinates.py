from dataclasses import dataclass
from math import asin, cos, radians, sin, sqrt
from typing import final

_EARTH_RADIUS_KM = 6371.0


@final
@dataclass(frozen=True)
class Coordinates:
    latitude: float
    longitude: float

    def __post_init__(self) -> None:
        if not -90.0 <= self.latitude <= 90.0:
            raise ValueError(f"latitude must be within [-90, 90], got {self.latitude}")
        if not -180.0 <= self.longitude <= 180.0:
            raise ValueError(f"longitude must be within [-180, 180], got {self.longitude}")

    def distance_km(self, other: "Coordinates") -> float:
        """Great-circle distance via Haversine — also ranks hotels by proximity in Python."""
        lat1, lon1, lat2, lon2 = map(
            radians, (self.latitude, self.longitude, other.latitude, other.longitude)
        )
        d_lat = lat2 - lat1
        d_lon = lon2 - lon1
        a = sin(d_lat / 2) ** 2 + cos(lat1) * cos(lat2) * sin(d_lon / 2) ** 2
        return 2 * _EARTH_RADIUS_KM * asin(sqrt(a))
