import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
import flet as ft
from httpx import HTTPError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from views.farmer_portal import buyer_contact
from views.farmer_portal import buyer_details
from data.farmer_portal.buyer_repository import (
    FarmerBuyerRepositoryError,
    SupabaseFarmerBuyerRepository,
)


class FakeQuery:
    def __init__(self, table_name, records, queries, error_table=None):
        self.table_name = table_name
        self.records = records
        self.queries = queries
        self.error_table = error_table
        self.operations = []
        queries.append(self)

    def select(self, fields):
        self.operations.append(("select", fields))
        return self

    def eq(self, field, value):
        self.operations.append(("eq", field, value))
        return self

    def in_(self, field, values):
        self.operations.append(("in", field, tuple(values)))
        return self

    def execute(self):
        if self.table_name == self.error_table:
            raise HTTPError("simulated Supabase failure")
        return SimpleNamespace(data=self.records.get(self.table_name, []))


class FakeSupabase:
    def __init__(self, records, error_table=None):
        self.records = records
        self.error_table = error_table
        self.queries = []

    def rpc(self, function_name, _arguments=None):
        if function_name != "has_permission":
            raise AssertionError(f"Unexpected RPC {function_name!r}")

        class FakeRpcQuery:
            def execute(inner_self):
                return SimpleNamespace(data=True)

        return FakeRpcQuery()

    def table(self, table_name):
        return FakeQuery(
            table_name,
            self.records,
            self.queries,
            error_table=self.error_table,
        )


def _records():
    return {
        "buyer_profiles": [
            {
                "id": "profile-1",
                "business_name": "Current Rice Buyer",
                "business_type": "Mill",
                "address": "Town A",
                "contact_number": "09170000001",
                "verification_status": "Verified",
                "is_active": True,
                "latitude": 14.6,
                "longitude": 121.0,
                "geocoding_status": "success",
            },
            {
                "id": "profile-inactive",
                "business_name": "Inactive Rice Buyer",
                "business_type": "Mill",
                "address": "Town B",
                "contact_number": "09170000002",
                "verification_status": "Verified",
                "is_active": False,
            },
            {
                "id": "profile-pending",
                "business_name": "Pending Rice Buyer",
                "business_type": "Mill",
                "address": "Town C",
                "contact_number": "09170000003",
                "verification_status": "Pending",
                "is_active": True,
            },
        ],
        "buyer_offers": [
            {
                "id": "offer-1",
                "buyer_id": "profile-1",
                "buying_price_per_kg": 23.5,
                "max_accepted_quantity_kg": 1500,
                "payment_method": "Bank transfer",
                "requirements": "Dry palay only",
                "verification_status": "Verified",
                "is_current": True,
            },
            {
                "id": "offer-pending",
                "buyer_id": "profile-1",
                "buying_price_per_kg": 24,
                "max_accepted_quantity_kg": 1000,
                "payment_method": "Cash",
                "requirements": "",
                "verification_status": "Pending Admin Verification",
                "is_current": True,
            },
            {
                "id": "offer-old",
                "buyer_id": "profile-1",
                "buying_price_per_kg": 22,
                "max_accepted_quantity_kg": 900,
                "payment_method": "Cash",
                "requirements": "",
                "verification_status": "Verified",
                "is_current": False,
            },
            {
                "id": "offer-inactive-profile",
                "buyer_id": "profile-inactive",
                "buying_price_per_kg": 22,
                "max_accepted_quantity_kg": 900,
                "payment_method": "Cash",
                "requirements": "",
                "verification_status": "Verified",
                "is_current": True,
            },
            {
                "id": "offer-pending-profile",
                "buyer_id": "profile-pending",
                "buying_price_per_kg": 22,
                "max_accepted_quantity_kg": 900,
                "payment_method": "Cash",
                "requirements": "",
                "verification_status": "Verified",
                "is_current": True,
            },
        ],
    }


def test_maps_only_verified_current_offers_for_active_verified_buyers(
    monkeypatch,
):
    from data.farmer_portal import buyer_repository

    monkeypatch.setattr(
        buyer_repository,
        "encryption_service_configured",
        lambda: False,
    )
    supabase = FakeSupabase(_records())

    buyers = SupabaseFarmerBuyerRepository(supabase).list_eligible_buyers(1500)

    assert len(buyers) == 1
    buyer = buyers[0]
    assert buyer.name == "Current Rice Buyer"
    assert buyer.location == "Town A"
    assert buyer.phone_number == ""
    assert buyer.price == "₱23.50 / kg"
    assert buyer.accepted_quantity == "Up to 1,500 kg"
    assert buyer.payment == "Bank transfer"
    assert buyer.requirements == "Dry palay only"
    assert buyer.buyer_profile_id == "profile-1"
    assert buyer.offer_id == "offer-1"
    assert buyer.business_type == "Mill"
    assert buyer.buyer_verification_status == "Verified"
    assert buyer.is_active is True
    assert buyer.offer_verification_status == "Verified"
    assert buyer.is_current is True
    assert buyer.verified is True
    assert buyer.is_sample is False
    assert buyer.distance == ""
    assert buyer.latitude == 14.6
    assert buyer.longitude == 121.0
    assert buyer.geocoding_status == "success"
    assert buyer.distance_km is None
    assert buyer.last_confirmed == ""
    assert buyer.description == ""
    assert buyer.payment_description == ""

    profile_query, offer_query = supabase.queries
    assert profile_query.table_name == "buyer_profiles"
    assert profile_query.operations[0] == (
        "select",
        "id,business_name,business_type,address,"
        "verification_status,is_active,latitude,longitude,geocoding_status",
    )
    assert ("eq", "verification_status", "Verified") in profile_query.operations
    assert ("eq", "is_active", True) in profile_query.operations
    assert offer_query.table_name == "buyer_offers"
    assert ("eq", "verification_status", "Verified") in offer_query.operations
    assert ("eq", "is_current", True) in offer_query.operations
    assert ("in", "buyer_id", ("profile-1",)) in offer_query.operations


def test_farmer_contact_uses_edge_client_without_render_url(monkeypatch):
    from data.farmer_portal import buyer_repository

    monkeypatch.delenv("UMANI_ENCRYPTION_SERVICE_URL", raising=False)
    monkeypatch.setattr(
        buyer_repository,
        "encryption_service_configured",
        lambda: True,
    )
    calls = []

    def get_contact(supabase, buyer_profile_id):
        calls.append((supabase, buyer_profile_id))
        return "09170000001"

    monkeypatch.setattr(
        buyer_repository,
        "get_authorized_contact_number",
        get_contact,
    )
    supabase = FakeSupabase(_records())

    [buyer] = SupabaseFarmerBuyerRepository(supabase).list_eligible_buyers(1500)

    assert buyer.phone_number == "09170000001"
    assert calls == [(supabase, "profile-1")]


def test_farmer_comparison_continues_when_edge_contact_lookup_fails(
    monkeypatch,
):
    from data.farmer_portal import buyer_repository

    monkeypatch.setattr(
        buyer_repository,
        "encryption_service_configured",
        lambda: True,
    )

    def unavailable(*_args):
        from services.encryption_client import EncryptionServiceUnavailable

        raise EncryptionServiceUnavailable("Edge Function unavailable.")

    monkeypatch.setattr(
        buyer_repository,
        "get_authorized_contact_number",
        unavailable,
    )
    supabase = FakeSupabase(_records())

    [buyer] = SupabaseFarmerBuyerRepository(supabase).list_eligible_buyers(1500)

    assert buyer.phone_number == ""
    assert buyer.name == "Current Rice Buyer"


@pytest.mark.parametrize(
    ("status", "latitude", "longitude", "expected"),
    [
        ("pending", 14.6, 121.0, (14.6, 121.0)),
        ("failed", 14.6, 121.0, (14.6, 121.0)),
        ("success", None, 121.0, (None, None)),
        ("success", 91.0, 121.0, (None, None)),
        ("success", 14.6, -181.0, (None, None)),
        ("success", 14.6, 121.0, (14.6, 121.0)),
    ],
)
def test_maps_only_valid_buyer_coordinates(
    status, latitude, longitude, expected
):
    records = _records()
    records["buyer_profiles"][0].update(
        {
            "latitude": latitude,
            "longitude": longitude,
            "geocoding_status": status,
        }
    )

    [buyer] = SupabaseFarmerBuyerRepository(
        FakeSupabase(records)
    ).list_eligible_buyers(1000)

    assert (buyer.latitude, buyer.longitude) == expected


def test_returns_empty_without_querying_offers_when_no_buyer_is_eligible():
    records = _records()
    records["buyer_profiles"] = [
        {
            "id": "inactive",
            "business_name": "Inactive Buyer",
            "verification_status": "Verified",
            "is_active": False,
        }
    ]
    supabase = FakeSupabase(records)

    assert SupabaseFarmerBuyerRepository(supabase).list_eligible_buyers(1000) == ()
    assert [query.table_name for query in supabase.queries] == ["buyer_profiles"]


def test_empty_offer_query_returns_no_buyers():
    records = _records()
    records["buyer_offers"] = []

    buyers = SupabaseFarmerBuyerRepository(
        FakeSupabase(records)
    ).list_eligible_buyers(1000)

    assert buyers == ()


def test_live_buyer_details_and_contact_hide_sample_data_and_show_requirements():
    buyer = buyer_details.Buyer(
        name="Current Rice Buyer",
        location="Town A",
        distance="",
        payment="Bank transfer",
        price="₱23.50 / kg",
        accepted_quantity="Up to 1,500 kg",
        payment_description="",
        description="",
        status="Verified",
        last_confirmed="",
        phone_number="09170000001",
        buyer_profile_id="profile-1",
        offer_id="offer-1",
        requirements="Dry palay only",
        buyer_verification_status="Verified",
        is_active=True,
        offer_verification_status="Verified",
        is_current=True,
        is_sample=False,
    )

    details = buyer_details.mobile_screen(
        1,
        buyer,
        lambda _event: None,
        lambda _event: None,
    )
    contact = buyer_contact.mobile_screen(
        1,
        buyer,
        lambda _event: None,
        lambda _event: None,
    )

    def text_values(control):
        values = []
        if isinstance(control, ft.Text):
            values.append(control.value)
        if getattr(control, "content", None) is not None:
            values.extend(text_values(control.content))
        for child in getattr(control, "controls", []) or []:
            values.extend(text_values(child))
        return values

    details_text = text_values(details)
    contact_text = text_values(contact)
    assert "Quality Requirements" in details_text
    assert "Dry palay only" in details_text
    assert not any("Last Confirmed" in value for value in details_text)
    assert "Distance" not in details_text
    assert "SAMPLE DATA" not in details_text
    assert "SAMPLE CONTACT" not in contact_text
    assert "Buyer contact number" in contact_text


@pytest.mark.parametrize("error_table", ["buyer_profiles", "buyer_offers"])
def test_database_query_errors_are_reported(error_table):
    supabase = FakeSupabase(_records(), error_table=error_table)

    with pytest.raises(FarmerBuyerRepositoryError):
        SupabaseFarmerBuyerRepository(supabase).list_eligible_buyers(1000)


@pytest.mark.parametrize(
    ("maximum", "harvest_quantity", "is_eligible"),
    [
        (1000, 1000, True),
        (1500, 1000, True),
        (999, 1000, False),
    ],
)
def test_filters_offers_by_harvest_quantity(
    maximum: int,
    harvest_quantity: int,
    is_eligible: bool,
) -> None:
    records = _records()
    records["buyer_offers"][0]["max_accepted_quantity_kg"] = maximum

    buyers = SupabaseFarmerBuyerRepository(
        FakeSupabase(records)
    ).list_eligible_buyers(harvest_quantity)

    assert bool(buyers) is is_eligible


@pytest.mark.parametrize(
    "harvest_quantity",
    [None, "invalid", "NaN", "Infinity", 0, -1],
)
def test_rejects_missing_or_invalid_harvest_quantity_before_queries(
    harvest_quantity,
) -> None:
    supabase = FakeSupabase(_records())

    with pytest.raises(FarmerBuyerRepositoryError):
        SupabaseFarmerBuyerRepository(supabase).list_eligible_buyers(
            harvest_quantity
        )

    assert supabase.queries == []


@pytest.mark.parametrize(
    "maximum",
    [None, "invalid", "NaN", "Infinity", 0, -1],
)
def test_invalid_offer_maximum_is_a_controlled_data_error(maximum) -> None:
    records = _records()
    records["buyer_offers"][0]["max_accepted_quantity_kg"] = maximum

    with pytest.raises(FarmerBuyerRepositoryError):
        SupabaseFarmerBuyerRepository(
            FakeSupabase(records)
        ).list_eligible_buyers(1000)
