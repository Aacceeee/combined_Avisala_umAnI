import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import flet as ft
import pytest

from farmer_portal import buyer_details
from farmer_portal import comparison_results
from farmer_portal.location import LocationResult


class FakePage:
    def __init__(self, width: int = 393) -> None:
        self.width = width
        self.height = 852 if width < 720 else 900
        self.controls = []

    def add(self, *controls) -> None:
        self.controls.extend(controls)

    def update(self) -> None:
        pass


def _buyer(
    *,
    latitude=0,
    longitude=1,
    geocoding_status="success",
) -> buyer_details.Buyer:
    return buyer_details.Buyer(
        name="Current Buyer",
        location="Buyer town",
        distance="",
        payment="Bank transfer",
        price="₱23.50 / kg",
        accepted_quantity="Up to 1,500 kg",
        payment_description="",
        description="",
        status="Verified",
        last_confirmed="",
        phone_number="09170000001",
        buyer_profile_id="buyer-profile-id",
        offer_id="buyer-offer-id",
        is_sample=False,
        latitude=latitude,
        longitude=longitude,
        geocoding_status=geocoding_status,
    )


def _walk(control):
    yield control
    content = getattr(control, "content", None)
    if content is not None:
        yield from _walk(content)
    for child in getattr(control, "controls", ()) or ():
        yield from _walk(child)


def _texts(control) -> set[str]:
    return {
        child.value
        for child in _walk(control)
        if isinstance(child, ft.Text) and isinstance(child.value, str)
    }


@pytest.mark.parametrize("width", [393, 1366])
def test_comparison_results_displays_calculated_distance_on_both_layouts(
    width: int,
) -> None:
    page = FakePage(width)
    buyer = _buyer()
    farmer_location = LocationResult(
        location_text=None,
        latitude=0,
        longitude=0,
        source="gps",
    )

    comparison_results.main(
        page,
        eligible_buyers=(buyer,),
        farmer_location=farmer_location,
    )

    assert "Buyer town · 111.2 km" in _texts(page.controls[0])
    [measured_buyer] = comparison_results._with_buyer_distances(
        (buyer,),
        farmer_location,
    )
    assert measured_buyer.distance_km == pytest.approx(111.195, abs=0.01)
    assert measured_buyer.distance == "111.2 km"


@pytest.mark.parametrize("width", [393, 1366])
@pytest.mark.parametrize(
    "farmer_location",
    [
        LocationResult(
            location_text="Manual address",
            latitude=None,
            longitude=None,
            source="manual",
        ),
        LocationResult(
            location_text=None,
            latitude=0,
            longitude=None,
            source="gps",
        ),
    ],
)
def test_missing_farmer_coordinates_show_unavailable_not_zero(
    width: int,
    farmer_location: LocationResult,
) -> None:
    page = FakePage(width)

    comparison_results.main(
        page,
        eligible_buyers=(_buyer(),),
        farmer_location=farmer_location,
    )

    text_values = _texts(page.controls[0])
    assert "Buyer town · Distance unavailable" in text_values
    assert not any(value.endswith("0 km") for value in text_values)


def test_unverified_buyer_coordinates_show_distance_unavailable() -> None:
    [measured_buyer] = comparison_results._with_buyer_distances(
        (_buyer(geocoding_status="pending"),),
        LocationResult(
            location_text=None,
            latitude=0,
            longitude=0,
            source="gps",
        ),
    )

    assert measured_buyer.distance_km is None
    assert measured_buyer.distance == "Distance unavailable"


def test_sample_buyer_distance_display_is_preserved() -> None:
    page = FakePage()

    comparison_results.main(
        page,
        farmer_location=LocationResult(
            location_text=None,
            latitude=0,
            longitude=0,
            source="gps",
        ),
    )

    assert "Pili, Camarines Sur · 2.4 km" in _texts(page.controls[0])
