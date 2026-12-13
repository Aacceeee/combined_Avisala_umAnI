import sys
from pathlib import Path

import pytest

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1] / "src" / "views" / "farmer_portal"),
)

from services.farmer_portal.distance import haversine_km


@pytest.mark.parametrize(
    ("origin", "destination", "expected_km"),
    [
        ((0, 0), (0, 1), 111.195),
        ((0, 0), (1, 0), 111.195),
        ((14.5995, 120.9842), (14.6760, 121.0437), 10.65),
    ],
)
def test_haversine_known_coordinate_pairs(origin, destination, expected_km) -> None:
    assert haversine_km(origin, destination) == pytest.approx(
        expected_km,
        abs=0.1,
    )


def test_haversine_identical_coordinates_return_zero() -> None:
    assert haversine_km((14.6, 121.0), (14.6, 121.0)) == 0


def test_haversine_accepts_numeric_coordinates_from_json_text() -> None:
    assert haversine_km(("0", "0"), ("0", "1")) == pytest.approx(
        111.195,
        abs=0.1,
    )


@pytest.mark.parametrize(
    ("origin", "destination"),
    [
        (None, (0, 0)),
        ((None, 0), (0, 0)),
        ((0, None), (0, 0)),
        (("not numeric", 0), (0, 0)),
        ((True, 0), (0, 0)),
        ((float("nan"), 0), (0, 0)),
        ((float("inf"), 0), (0, 0)),
        ((91, 0), (0, 0)),
        ((0, 181), (0, 0)),
        ((0, 0), (-91, 0)),
        ((0, 0), (0, -181)),
    ],
)
def test_haversine_rejects_missing_or_invalid_coordinates(
    origin, destination
) -> None:
    with pytest.raises(ValueError):
        haversine_km(origin, destination)
