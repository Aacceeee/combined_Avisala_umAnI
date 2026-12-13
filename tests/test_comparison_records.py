from __future__ import annotations

import logging
from dataclasses import replace
from types import SimpleNamespace

import pytest

from views.farmer_portal import comparison_records


class MissingColumnError(RuntimeError):
    code = "42703"


class FakeComparisonQuery:
    def __init__(
        self,
        rows: list[dict[str, object]],
        *,
        fail: bool = False,
        fail_extended: bool = False,
    ) -> None:
        self.rows = rows
        self.fail = fail
        self.fail_extended = fail_extended
        self.filters: list[tuple[str, str]] = []
        self.inserted: dict[str, object] | None = None
        self.inserted_rows: list[dict[str, object]] | None = None
        self.in_filter: tuple[str, tuple[str, ...]] | None = None
        self.selected_columns: str | None = None
        self.select_calls: list[str] = []

    def select(self, columns: str) -> FakeComparisonQuery:
        self.selected_columns = columns
        self.select_calls.append(columns)
        if self.fail_extended and "buyer_results" in columns:
            raise MissingColumnError("new comparison columns are not deployed")
        return self

    def eq(self, column: str, value: str) -> FakeComparisonQuery:
        self.filters.append((column, value))
        return self

    def in_(
        self,
        column: str,
        values: list[str],
    ) -> FakeComparisonQuery:
        self.in_filter = (column, tuple(values))
        return self

    def order(
        self,
        _column: str,
        *,
        desc: bool = False,
    ) -> FakeComparisonQuery:
        if _column == "created_at":
            assert desc is True
        return self

    def insert(self, payload: dict[str, object]) -> FakeComparisonQuery:
        if isinstance(payload, list):
            self.inserted_rows = payload
        else:
            self.inserted = payload
        return self

    def single(self) -> FakeComparisonQuery:
        return self

    def execute(self) -> SimpleNamespace:
        if self.fail:
            raise RuntimeError("database request failed")
        if self.inserted_rows is not None:
            return SimpleNamespace(data=self.inserted_rows)
        if self.inserted is not None:
            row = dict(self.inserted)
            row.update(
                {
                    "id": "saved-id",
                    "created_at": "2026-11-20T08:30:00Z",
                }
            )
            return SimpleNamespace(
                data=row
            )
        matching_rows = self.rows
        if self.filters:
            column, value = self.filters[-1]
            matching_rows = [
                row for row in matching_rows if row.get(column) == value
            ]
        if self.in_filter is not None:
            column, values = self.in_filter
            matching_rows = [
                row for row in matching_rows if row.get(column) in values
            ]
        return SimpleNamespace(data=matching_rows)


class FakeSupabase:
    def __init__(
        self,
        user_id: str,
        rows: list[dict[str, object]] | None = None,
        *,
        fail: bool = False,
        fail_extended: bool = False,
        result_rows: list[dict[str, object]] | None = None,
        profiles: list[dict[str, object]] | None = None,
        offers: list[dict[str, object]] | None = None,
        permission_allowed: bool = True,
    ) -> None:
        self.permission_allowed = permission_allowed
        self.rpc_calls: list[tuple[str, dict[str, object] | None]] = []
        self.auth = SimpleNamespace(
            get_user=lambda: SimpleNamespace(
                user=SimpleNamespace(id=user_id)
            )
        )
        self.query = FakeComparisonQuery(
            rows or [],
            fail=fail,
            fail_extended=fail_extended,
        )
        self.result_query = FakeComparisonQuery(result_rows or [], fail=fail)
        self.profile_query = FakeComparisonQuery(profiles or [], fail=fail)
        self.offer_query = FakeComparisonQuery(offers or [], fail=fail)

    def table(self, table_name: str) -> FakeComparisonQuery:
        return {
            "comparisons": self.query,
            "comparison_results": self.result_query,
            "buyer_profiles": self.profile_query,
            "buyer_offers": self.offer_query,
        }[table_name]

    def rpc(self, function_name: str, arguments=None):
        self.rpc_calls.append((function_name, arguments))
        permission_allowed = self.permission_allowed

        class FakeRpcQuery:
            def execute(inner_self):
                if function_name == "has_permission":
                    return SimpleNamespace(data=permission_allowed)
                if function_name == "update_farmer_comparison":
                    return SimpleNamespace(
                        data=arguments["target_comparison_id"]
                    )
                return SimpleNamespace(data=None)

        return FakeRpcQuery()


def _row(record_id: str, farmer_id: str, quantity: int) -> dict[str, object]:
    return {
        "id": record_id,
        "farmer_id": farmer_id,
        "crop": "Palay",
        "quantity_kg": quantity,
        "location": "Nabua",
        "created_at": "2026-11-20T08:30:00Z",
    }


def _buyer_result() -> comparison_records.ComparisonBuyerRecord:
    return comparison_records.ComparisonBuyerRecord(
        buyer_id="buyer-profile-id",
        offer_id="buyer-offer-id",
        name="Current Buyer",
        location="Buyer town",
        distance_km=12.34,
        price_per_kg="23.50",
        price="₱23.50 / kg",
        payment="Bank transfer",
        accepted_quantity="Up to 1,500 kg",
        payment_description="Paid after weighing.",
        description="Verified local buyer.",
        status="Verified",
        last_confirmed="",
        phone_number="",
        business_type="Rice trader",
        requirements="Dry palay.",
        rank=1,
        score=0.75,
    )


def test_comparison_history_is_scoped_to_the_current_authenticated_farmer() -> None:
    rows = [
        _row("janline-record", "janline-id", 500),
        _row("ace-record", "ace-id", 900),
    ]

    janline_client = FakeSupabase("janline-id", rows)
    ace_client = FakeSupabase("ace-id", rows)

    janline_records = comparison_records.load_comparison_records(janline_client)
    ace_records = comparison_records.load_comparison_records(ace_client)

    assert [record.id for record in janline_records] == ["janline-record"]
    assert [record.id for record in ace_records] == ["ace-record"]
    assert janline_client.query.filters == [("farmer_id", "janline-id")]
    assert ace_client.query.filters == [("farmer_id", "ace-id")]


def test_empty_history_requires_a_successful_database_query() -> None:
    empty_client = FakeSupabase("farmer-id")
    failed_client = FakeSupabase("farmer-id", fail=True)

    assert comparison_records.load_comparison_records(empty_client) == ()
    with pytest.raises(comparison_records.ComparisonRecordsLoadError):
        comparison_records.load_comparison_records(failed_client)


def test_legacy_history_loads_and_caches_missing_snapshot_columns(
    caplog: pytest.LogCaptureFixture,
) -> None:
    client = FakeSupabase(
        "farmer-id",
        [_row("legacy-record", "farmer-id", 600)],
        fail_extended=True,
    )
    caplog.set_level(logging.DEBUG, logger="views.farmer_portal.comparison_records")

    records = comparison_records.load_comparison_records(client)
    comparison_records.load_comparison_records(client)

    assert [record.id for record in records] == ["legacy-record"]
    assert client.query.selected_columns == (
        "id,crop,quantity_kg,location,created_at"
    )
    assert client.query.select_calls == [
        (
            "id,crop,quantity_kg,location,created_at,top_buyer_id,"
            "top_buyer_name,distance_km,origin_latitude,origin_longitude,"
            "buyer_results"
        ),
        "id,crop,quantity_kg,location,created_at",
        "id,crop,quantity_kg,location,created_at",
    ]
    fallback_logs = [
        record
        for record in caplog.records
        if "Comparison snapshot columns are not deployed" in record.message
    ]
    assert len(fallback_logs) == 1
    assert fallback_logs[0].levelno == logging.DEBUG


def test_history_retrieves_traders_by_their_comparison_id_and_real_ids() -> None:
    client = FakeSupabase(
        "farmer-id",
        [_row("saved-comparison", "farmer-id", 800)],
        result_rows=[
            {
                "comparison_id": "saved-comparison",
                "buyer_id": "trader-profile",
                "offer_id": "trader-offer",
                "rank": 1,
                "score": 0.8,
            }
        ],
        profiles=[
            {
                "id": "trader-profile",
                "business_name": "Actual Trader",
                "business_type": "Mill",
                "address": "Pili",
                "contact_number": "09170000001",
                "verification_status": "Verified",
                "is_active": True,
            }
        ],
        offers=[
            {
                "id": "trader-offer",
                "buyer_id": "trader-profile",
                "buying_price_per_kg": 23.5,
                "max_accepted_quantity_kg": 1500,
                "payment_method": "Bank transfer",
                "requirements": "Dry palay",
                "verification_status": "Verified",
                "is_current": True,
            }
        ],
    )

    [record] = comparison_records.load_comparison_records(client)

    assert client.result_query.in_filter == (
        "comparison_id",
        ("saved-comparison",),
    )
    assert record.id == "saved-comparison"
    assert record.top_buyer == "Actual Trader"
    assert record.top_buyer_id == "trader-profile"
    assert record.buyer_results[0].offer_id == "trader-offer"
    assert record.buyer_results[0].name == "Actual Trader"


def test_comparison_save_persists_buyer_and_distance_snapshot() -> None:
    client = FakeSupabase("farmer-id")

    saved = comparison_records.save_comparison_record(
        client,
        quantity_kg="1250",
        location="Pili, Camarines Sur",
        origin_latitude=14.6,
        origin_longitude=121.0,
        buyer_results=(_buyer_result(),),
    )

    assert client.query.inserted is not None
    assert client.query.inserted["farmer_id"] == "farmer-id"
    assert client.query.inserted["quantity_kg"] == "1250"
    assert client.query.inserted["origin_latitude"] == 14.6
    assert client.query.inserted["origin_longitude"] == 121.0
    assert client.query.inserted["distance_km"] == 12.34
    assert client.query.inserted["top_buyer_id"] == "buyer-profile-id"
    assert client.query.inserted["top_buyer_name"] == "Current Buyer"
    assert client.query.inserted["buyer_results"] == [
        {
            "buyer_id": "buyer-profile-id",
            "offer_id": "buyer-offer-id",
            "name": "Current Buyer",
            "location": "Buyer town",
            "distance_km": 12.34,
            "price_per_kg": "23.50",
            "price": "₱23.50 / kg",
            "payment": "Bank transfer",
            "accepted_quantity": "Up to 1,500 kg",
            "payment_description": "Paid after weighing.",
            "description": "Verified local buyer.",
            "status": "Verified",
            "last_confirmed": "",
            "phone_number": "",
            "business_type": "Rice trader",
            "requirements": "Dry palay.",
            "rank": 1,
            "score": 0.75,
        }
    ]
    assert saved.id == "saved-id"
    assert saved.quantity_kg == 1250
    assert saved.top_buyer == "Current Buyer"
    assert saved.distance_km == 12.34
    assert saved.buyer_results == (_buyer_result(),)
    assert client.result_query.inserted_rows == [
        {
            "comparison_id": "saved-id",
            "buyer_id": "buyer-profile-id",
            "offer_id": "buyer-offer-id",
            "rank": 1,
            "score": 0.75,
        }
    ]


def test_incomplete_comparison_is_saved_without_assigning_ranks() -> None:
    client = FakeSupabase("farmer-id")
    unranked_buyer = replace(_buyer_result(), rank=None, score=None)

    saved = comparison_records.save_comparison_record(
        client,
        quantity_kg="1250",
        location="Pili, Camarines Sur",
        origin_latitude=14.6,
        origin_longitude=121.0,
        buyer_results=(unranked_buyer,),
        comparison_status="incomplete",
    )

    assert client.query.inserted is not None
    assert client.query.inserted["top_buyer_id"] is None
    assert client.query.inserted["top_buyer_name"] == "Ranking incomplete"
    assert client.query.inserted["distance_km"] is None
    assert client.query.inserted["buyer_results"][0]["rank"] is None
    assert client.query.inserted["buyer_results"][0]["score"] is None
    assert client.result_query.inserted_rows == [
        {
            "comparison_id": "saved-id",
            "buyer_id": "buyer-profile-id",
            "offer_id": "buyer-offer-id",
            "rank": None,
            "score": None,
        }
    ]
    assert saved.top_buyer == "Ranking incomplete"
    assert saved.top_buyer_id is None
    assert saved.buyer_results == (unranked_buyer,)


def test_comparison_save_falls_back_when_snapshot_columns_are_not_deployed(
) -> None:
    client = FakeSupabase("farmer-id", fail_extended=True)

    saved = comparison_records.save_comparison_record(
        client,
        quantity_kg="1250",
        location="Pili, Camarines Sur",
        origin_latitude=14.6,
        origin_longitude=121.0,
        buyer_results=(_buyer_result(),),
    )

    assert client.query.inserted == {
        "farmer_id": "farmer-id",
        "crop": "Palay",
        "quantity_kg": "1250",
        "location": "Pili, Camarines Sur",
    }
    assert client.result_query.inserted_rows == [
        {
            "comparison_id": "saved-id",
            "buyer_id": "buyer-profile-id",
            "offer_id": "buyer-offer-id",
            "rank": 1,
            "score": 0.75,
        }
    ]
    assert saved.id == "saved-id"


def test_loaded_incomplete_comparison_keeps_buyer_unranked() -> None:
    row = _row("incomplete", "farmer-id", 1250)
    row.update(
        {
            "top_buyer_id": None,
            "top_buyer_name": "Ranking incomplete",
            "distance_km": None,
            "origin_latitude": 14.6,
            "origin_longitude": 121.0,
            "buyer_results": [
                {
                    "buyer_id": "buyer-profile-id",
                    "offer_id": "buyer-offer-id",
                    "name": "Current Buyer",
                    "location": "Buyer town",
                    "distance_km": None,
                    "price_per_kg": "23.50",
                    "price": "₱23.50 / kg",
                    "payment": "Bank transfer",
                    "accepted_quantity": "Up to 1,500 kg",
                    "payment_description": "",
                    "description": "",
                    "status": "Verified",
                    "last_confirmed": "",
                    "phone_number": "",
                    "business_type": "Rice trader",
                    "requirements": "",
                    "rank": None,
                    "score": None,
                }
            ],
        }
    )
    client = FakeSupabase("farmer-id", [row])

    [record] = comparison_records.load_comparison_records(client)

    assert record.top_buyer == "Ranking incomplete"
    assert record.top_buyer_id is None
    assert record.buyer_results[0].rank is None
    assert record.buyer_results[0].score is None


def test_loaded_legacy_comparison_has_no_fake_buyer_snapshot() -> None:
    client = FakeSupabase("farmer-id", [_row("legacy", "farmer-id", 600)])

    record = comparison_records.load_comparison_records(client)[0]

    assert record.top_buyer == "Not available"
    assert record.buyer_results == ()


def test_failed_comparison_insert_does_not_return_a_saved_record() -> None:
    client = FakeSupabase("farmer-id", fail=True)

    with pytest.raises(comparison_records.ComparisonRecordSaveError):
        comparison_records.save_comparison_record(
            client,
            quantity_kg=500,
            location="Pili",
            origin_latitude=None,
            origin_longitude=None,
            buyer_results=(_buyer_result(),),
        )


def test_comparison_update_checks_permission_and_uses_owned_record_rpc() -> None:
    client = FakeSupabase("farmer-id")

    comparison_records.update_comparison_record(
        client,
        "comparison-id",
        quantity_kg="1250",
        location="Pili, Camarines Sur",
    )

    assert client.rpc_calls == [
        (
            "has_permission",
            {"target_permission_key": "farmer.comparison:update_own"},
        ),
        (
            "update_farmer_comparison",
            {
                "target_comparison_id": "comparison-id",
                "new_quantity_kg": "1250",
                "new_location": "Pili, Camarines Sur",
            },
        ),
    ]


def test_comparison_delete_checks_permission_and_uses_cascade_rpc() -> None:
    client = FakeSupabase("farmer-id")

    comparison_records.delete_comparison_record(client, "comparison-id")

    assert client.rpc_calls == [
        (
            "has_permission",
            {"target_permission_key": "farmer.comparison:delete_own"},
        ),
        (
            "delete_farmer_comparison",
            {"target_comparison_id": "comparison-id"},
        ),
    ]


def test_comparison_service_fails_closed_when_permission_is_denied() -> None:
    client = FakeSupabase("farmer-id", permission_allowed=False)

    with pytest.raises(PermissionError, match="not permitted"):
        comparison_records.delete_comparison_record(client, "comparison-id")

    assert client.rpc_calls == [
        (
            "has_permission",
            {"target_permission_key": "farmer.comparison:delete_own"},
        ),
        (
            "has_permission",
            {"target_permission_key": "farmer.comparison.delete_own"},
        ),
    ]
