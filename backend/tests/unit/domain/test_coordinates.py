import pytest

from app.domain.value_objects.coordinates import Coordinates


@pytest.mark.parametrize("latitude", [-90.1, 90.1])
def test_rejects_out_of_range_latitude(latitude: float) -> None:
    with pytest.raises(ValueError, match="latitude"):
        Coordinates(latitude=latitude, longitude=0.0)


@pytest.mark.parametrize("longitude", [-180.1, 180.1])
def test_rejects_out_of_range_longitude(longitude: float) -> None:
    with pytest.raises(ValueError, match="longitude"):
        Coordinates(latitude=0.0, longitude=longitude)


def test_distance_to_self_is_zero() -> None:
    point = Coordinates(latitude=51.2277, longitude=6.7735)
    assert point.distance_km(point) == pytest.approx(0.0, abs=1e-6)


def test_distance_matches_known_city_pair() -> None:
    # Duesseldorf -> Cologne is ~35-40km great-circle.
    duesseldorf = Coordinates(latitude=51.2277, longitude=6.7735)
    cologne = Coordinates(latitude=50.9375, longitude=6.9603)
    distance = duesseldorf.distance_km(cologne)
    assert 30.0 < distance < 45.0
