import pytest

from app.domain.entities.hotel import Hotel
from app.domain.value_objects.coordinates import Coordinates

_REFERENCE = Coordinates(latitude=51.5136, longitude=7.4653)  # Dortmund


def test_rejects_empty_name() -> None:
    with pytest.raises(ValueError, match="name"):
        Hotel(id=1, name="  ", city="Test", coordinates=_REFERENCE, description="")
