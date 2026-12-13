import sys
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import flet as ft
import pytest

from services.farmer_portal import ahp
from views.farmer_portal import comparison_records
from views.farmer_portal import buyer_details
from views.farmer_portal import comparison_results
from services.farmer_portal.distance import haversine_km
from views.farmer_portal.location import LocationResult


class FakePage:
    def __init__(self, width: int = 393) -> None:
        self.width = width
        self.height = 852 if width < 720 else 900
        self.controls = []
        self.dialogs = []
        self.show_dialog = self.dialogs.append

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
        price_per_kg=Decimal("23.50"),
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


def test_unverified_buyer_coordinates_are_not_used_for_distance() -> None:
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


def test_missing_farmer_profile_failure_has_actionable_feedback() -> None:
    class ForeignKeyError(Exception):
        code = "23503"

    error = RuntimeError("save failed")
    error.__cause__ = ForeignKeyError(
        "comparisons_farmer_id_fkey references farmer_profiles"
    )

    assert comparison_results._save_failure_message(error) == (
        "Your farmer profile is missing from the database, so this "
        "comparison cannot be saved. Please contact support."
    )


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


def test_landscape_comparison_results_route_uses_responsive_desktop_screen(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    page = FakePage(650)
    page.height = 390
    expected_screen = ft.Container()
    captured = {}

    def desktop_screen(width, height, *_args, **_kwargs):
        captured.update(width=width, height=height)
        return expected_screen

    def unexpected_mobile_screen(*_args, **_kwargs):
        raise AssertionError("Landscape must not use the fixed portrait canvas.")

    monkeypatch.setattr(comparison_results, "desktop_screen", desktop_screen)
    monkeypatch.setattr(comparison_results, "mobile_screen", unexpected_mobile_screen)

    comparison_results.main(page, eligible_buyers=())

    assert captured == {"width": 650, "height": 390}
    assert page.controls[0].content.controls[-1] is expected_screen


@pytest.mark.parametrize(
    ("width", "height", "card_height", "panel_content_height"),
    [
        (1366, 382, 344, 522),
        (1366, 697, 344, 522),
        (650, 390, 102, 391),
    ],
)
def test_landscape_incomplete_results_panel_fits_cards_and_action_row(
    width: int,
    height: int,
    card_height: int,
    panel_content_height: int,
) -> None:
    buyers = (
        _buyer(),
        replace(
            _buyer(latitude=1, longitude=1),
            name="Another Buyer",
            buyer_profile_id="another-profile-id",
            offer_id="another-offer-id",
        ),
    )
    evaluations = tuple(
        ahp.BuyerEvaluation(
            buyer_id=buyer.buyer_profile_id or "",
            offered_price=buyer.price,
            distance=buyer.distance,
            payment_method=buyer.payment,
        )
        for buyer in buyers
    )
    result = ahp.ComparisonResult(
        status="incomplete",
        buyers=evaluations,
    )
    buyers_by_id = {
        buyer.buyer_profile_id or "": buyer
        for buyer in buyers
    }
    screen = comparison_results.desktop_screen(
        width,
        height,
        lambda _buyer: lambda _event: None,
        lambda _event: None,
        lambda _event: None,
        buyers=buyers,
        sample_data=False,
        comparison_result=result,
        buyers_by_id=buyers_by_id,
        save_label="Complete to Save",
    )
    panel, action_row = screen.controls[1:]
    scale = max(0.45, min(width / 1366, height / 900))
    result_rows = panel.content.controls[1]
    cards = (
        result_rows.controls[0].controls
        if width >= comparison_results.DESKTOP_GRID_BREAKPOINT
        else result_rows.controls
    )

    assert "Comparison incomplete" in _texts(panel)
    assert panel.content.scroll == ft.ScrollMode.AUTO
    assert len(cards) == len(buyers)
    assert all(card.height == pytest.approx(card_height * scale) for card in cards)
    assert panel.height >= panel_content_height * scale
    assert panel.top < (height - panel.height) / 2
    assert action_row.top + 50 * scale <= height - 16 * scale


def test_incomplete_ranking_can_open_selected_buyer_details() -> None:
    page = FakePage()
    buyer = _buyer()
    another_buyer = replace(
        _buyer(latitude=1, longitude=1),
        name="Another Buyer",
        buyer_profile_id="another-profile-id",
        offer_id="another-offer-id",
    )
    comparison_results.main(
        page,
        eligible_buyers=(buyer, another_buyer),
        farmer_location=LocationResult(
            location_text=None,
            latitude=0,
            longitude=0,
            source="gps",
        ),
        criteria_judgments={
            ("offered_price", "distance"): 3,
            ("offered_price", "payment_conditions"): 5,
            ("distance", "payment_conditions"): 3,
        },
        payment_method_judgments={
            ("cash_upon_weighing", "bank_transfer"): 1 / 3,
            ("cash_upon_weighing", "cash_on_delivery"): 1 / 3,
            ("bank_transfer", "cash_on_delivery"): 3,
        },
    )

    assert "Comparison incomplete" in _texts(page.controls[0])
    details_button = next(
        control
        for control in _walk(page.controls[0])
        if isinstance(control, ft.Container)
        and control.on_click is not None
        and isinstance(control.content, ft.Row)
        and any(
            isinstance(child, ft.Text) and child.value == "View Full\nDetails"
            for child in control.content.controls
        )
    )
    details_button.on_click(None)

    text_values = _texts(page.controls[0])
    assert "Buyer Details" in text_values
    assert len({buyer.name, another_buyer.name} & text_values) == 1


def test_completed_comparison_is_saved_and_confirmed_to_farmer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    page = FakePage()
    dialogs = []
    page.show_dialog = dialogs.append
    buyer = _buyer()
    nearby_buyer = replace(
        _buyer(latitude=14.7, longitude=121.1),
        name="Nearby Buyer",
        buyer_profile_id="nearby-profile-id",
        offer_id="nearby-offer-id",
    )
    save_calls = []
    new_comparison_calls = []

    class FakeBuyerRepository:
        def __init__(self, _supabase) -> None:
            pass

        def list_eligible_buyers(self, _quantity):
            return (buyer, nearby_buyer)

    def save_record(
        _supabase,
        *,
        quantity_kg,
        location,
        origin_latitude,
        origin_longitude,
        buyer_results,
        comparison_status,
    ):
        save_calls.append(
            (
                quantity_kg,
                location,
                origin_latitude,
                origin_longitude,
                buyer_results,
                comparison_status,
            )
        )
        return comparison_records.ComparisonRecord(
            id="saved-id",
            crop="Palay",
            quantity_kg=1250,
            location=location,
            compared_on=date(2026, 12, 8),
            top_buyer="Current Buyer",
        )

    monkeypatch.setattr(
        comparison_results.buyer_repository,
        "SupabaseFarmerBuyerRepository",
        FakeBuyerRepository,
    )
    monkeypatch.setattr(
        comparison_results.comparison_records,
        "save_comparison_record",
        save_record,
    )

    comparison_results.main(
        page,
        supabase=object(),
        farmer_location=LocationResult(
            location_text=None,
            latitude=14.6,
            longitude=121.0,
            source="gps",
        ),
        harvest_quantity_kg=Decimal("1250.50"),
        criteria_judgments={
            ("offered_price", "distance"): 1,
            ("offered_price", "payment_conditions"): 1,
            ("distance", "payment_conditions"): 1,
        },
        payment_method_judgments={
            ("cash_upon_weighing", "bank_transfer"): 1,
            ("cash_upon_weighing", "cash_on_delivery"): 1,
            ("bank_transfer", "cash_on_delivery"): 1,
        },
        on_start_new_comparison=new_comparison_calls.append,
    )

    assert len(save_calls) == 1
    (
        quantity,
        location,
        latitude,
        longitude,
        buyer_results,
        comparison_status,
    ) = save_calls[0]
    assert quantity == Decimal("1250.50")
    assert location == "14.600000, 121.000000"
    assert latitude == 14.6
    assert longitude == 121.0
    assert comparison_status == "ranked"
    buyer_distances = {
        item.buyer_id: item.distance_km for item in buyer_results
    }
    assert buyer_distances["buyer-profile-id"] == pytest.approx(
        haversine_km((14.6, 121.0), (0, 1))
    )
    assert buyer_distances["nearby-profile-id"] == pytest.approx(
        haversine_km((14.6, 121.0), (14.7, 121.1))
    )
    assert next(item for item in buyer_results if item.rank == 1).name == (
        "Nearby Buyer"
    )
    assert dialogs
    assert "Comparison saved to history." in _texts(dialogs[-1])
    assert "Saved to History" in _texts(page.controls[0])

    new_comparison_button = next(
        control
        for control in _walk(page.controls[0])
        if isinstance(control, ft.Container)
        and control.on_click is not None
        and isinstance(control.content, ft.Row)
        and "New Comparison" in _texts(control.content)
    )
    new_comparison_button.on_click(None)
    assert len(new_comparison_calls) == 1


def test_incomplete_comparison_is_saved_without_claiming_a_top_buyer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    page = FakePage()
    dialogs = []
    page.show_dialog = dialogs.append
    buyer = _buyer()
    another_buyer = replace(
        _buyer(latitude=1, longitude=1),
        name="Another Buyer",
        buyer_profile_id="another-profile-id",
        offer_id="another-offer-id",
    )
    saved_comparisons = []

    class FakeBuyerRepository:
        def __init__(self, _supabase) -> None:
            pass

        def list_eligible_buyers(self, _quantity):
            return (buyer, another_buyer)

    def save_record(_supabase, **kwargs):
        saved_comparisons.append(kwargs)
        return comparison_records.ComparisonRecord(
            id="saved-incomplete-id",
            crop="Palay",
            quantity_kg=500,
            location=kwargs["location"] or "Not provided",
            compared_on=date(2026, 12, 8),
            top_buyer="Ranking incomplete",
        )

    monkeypatch.setattr(
        comparison_results.buyer_repository,
        "SupabaseFarmerBuyerRepository",
        FakeBuyerRepository,
    )
    monkeypatch.setattr(
        comparison_results.comparison_records,
        "save_comparison_record",
        save_record,
    )

    comparison_results.main(
        page,
        supabase=object(),
        farmer_location=LocationResult(
            location_text=None,
            latitude=0,
            longitude=0,
            source="gps",
        ),
        harvest_quantity_kg=500,
        criteria_judgments={
            ("offered_price", "distance"): 3,
            ("offered_price", "payment_conditions"): 5,
            ("distance", "payment_conditions"): 3,
        },
        payment_method_judgments={
            ("cash_upon_weighing", "bank_transfer"): 1 / 3,
            ("cash_upon_weighing", "cash_on_delivery"): 1 / 3,
            ("bank_transfer", "cash_on_delivery"): 3,
        },
    )

    assert len(saved_comparisons) == 1
    assert saved_comparisons[0]["comparison_status"] == "incomplete"
    assert all(
        item.rank is None and item.score is None
        for item in saved_comparisons[0]["buyer_results"]
    )
    assert "Saved to History" in _texts(page.controls[0])
    assert dialogs
    assert (
        "Incomplete comparison saved to history. Rankings are unavailable."
        in _texts(dialogs[-1])
    )


def test_failed_save_can_be_retried_without_claiming_success(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    page = FakePage()
    dialogs = []
    page.show_dialog = dialogs.append
    attempts = []

    class FakeBuyerRepository:
        def __init__(self, _supabase) -> None:
            pass

        def list_eligible_buyers(self, _quantity):
            return (_buyer(),)

    def save_record(_supabase, **kwargs):
        attempts.append(kwargs)
        if len(attempts) == 1:
            raise RuntimeError("insert denied")
        return comparison_records.ComparisonRecord(
            id="saved-id",
            crop="Palay",
            quantity_kg=500,
            location=kwargs["location"] or "Not provided",
            compared_on=date(2026, 12, 8),
            top_buyer="Current Buyer",
        )

    monkeypatch.setattr(
        comparison_results.buyer_repository,
        "SupabaseFarmerBuyerRepository",
        FakeBuyerRepository,
    )
    monkeypatch.setattr(
        comparison_results.comparison_records,
        "save_comparison_record",
        save_record,
    )

    comparison_results.main(
        page,
        supabase=object(),
        farmer_location=LocationResult(
            location_text="Pili, Camarines Sur",
            latitude=14.6,
            longitude=121.0,
            source="manual",
        ),
        harvest_quantity_kg=500,
        criteria_judgments={
            ("offered_price", "distance"): 1,
            ("offered_price", "payment_conditions"): 1,
            ("distance", "payment_conditions"): 1,
        },
        payment_method_judgments={
            ("cash_upon_weighing", "bank_transfer"): 1,
            ("cash_upon_weighing", "cash_on_delivery"): 1,
            ("bank_transfer", "cash_on_delivery"): 1,
        },
    )

    assert len(attempts) == 1
    assert "Retry Save" in _texts(page.controls[0])
    assert "Saved to History" not in _texts(page.controls[0])
    retry_button = next(
        control
        for control in _walk(page.controls[0])
        if isinstance(control, ft.Container)
        and control.on_click is not None
        and isinstance(control.content, ft.Row)
        and "Retry Save" in _texts(control.content)
    )

    retry_button.on_click(None)

    assert len(attempts) == 2
    assert "Saved to History" in _texts(page.controls[0])
    assert dialogs
    assert "Comparison saved to history." in _texts(dialogs[-1])


def test_incomplete_comparison_is_not_saved(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    page = FakePage()
    dialogs = []
    page.show_dialog = dialogs.append

    class FakeBuyerRepository:
        def __init__(self, _supabase) -> None:
            pass

        def list_eligible_buyers(self, _quantity):
            return (_buyer(),)

    def fail_if_saved(*_args, **_kwargs):
        raise AssertionError("incomplete comparisons must not be saved")

    monkeypatch.setattr(
        comparison_results.buyer_repository,
        "SupabaseFarmerBuyerRepository",
        FakeBuyerRepository,
    )
    monkeypatch.setattr(
        comparison_results.comparison_records,
        "save_comparison_record",
        fail_if_saved,
    )

    comparison_results.main(
        page,
        supabase=object(),
        harvest_quantity_kg=Decimal("1250"),
        criteria_judgments=None,
        payment_method_judgments=None,
    )

    assert dialogs
    assert (
        "Comparison preferences are incomplete; this comparison was not saved."
        in _texts(dialogs[-1])
    )
