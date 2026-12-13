from decimal import Decimal

from views.admin_portal.dashboard_summary import (
    DashboardSummary,
    compute_dashboard_summary,
    format_price,
)
from data.admin_portal.data import AdminBuyer


def _buyer(
    *,
    business_name: str = "Buyer",
    business_type: str = "Rice Mill",
    active: bool = True,
    offer_submitted: bool = True,
    offer_price: str | None = "₱18.50 / kg",
) -> AdminBuyer:
    return AdminBuyer(
        business_name=business_name,
        business_type=business_type,
        active=active,
        offer_status="Verified" if offer_submitted else "No Offer",
        email=f"{business_name.lower().replace(' ', '')}@example.com",
        account_identifier=business_name.lower().replace(" ", "-"),
        offer_price=offer_price,
        offer_submitted=offer_submitted,
    )


def test_compute_summary_total_active_inactive() -> None:
    buyers = [
        _buyer(business_name="Buyer A", active=True),
        _buyer(business_name="Buyer B", active=True),
        _buyer(business_name="Buyer C", active=False),
    ]
    summary = compute_dashboard_summary(buyers)
    assert summary.total_buyers == 3
    assert summary.active_buyers == 2
    assert summary.inactive_buyers == 1


def test_compute_summary_with_and_without_offers() -> None:
    buyers = [
        _buyer(business_name="Buyer A", offer_submitted=True),
        _buyer(business_name="Buyer B", offer_submitted=True),
        _buyer(business_name="Buyer C", offer_submitted=False),
        _buyer(business_name="Buyer D", offer_submitted=False),
    ]
    summary = compute_dashboard_summary(buyers)
    assert summary.buyers_with_offers == 2
    assert summary.buyers_without_offers == 2


def test_compute_summary_count_per_business_type() -> None:
    buyers = [
        _buyer(business_name="A", business_type="Rice Mill"),
        _buyer(business_name="B", business_type="Palay Trader"),
        _buyer(business_name="C", business_type="Rice Mill"),
        _buyer(business_name="D", business_type="Cooperative"),
        _buyer(business_name="E", business_type="Rice Mill"),
    ]
    summary = compute_dashboard_summary(buyers)
    assert summary.count_per_business_type == {
        "Rice Mill": 3,
        "Palay Trader": 1,
        "Cooperative": 1,
    }


def test_compute_summary_min_max_buying_price() -> None:
    buyers = [
        _buyer(business_name="A", offer_price="₱18.50 / kg"),
        _buyer(business_name="B", offer_price="₱17.20 / kg"),
        _buyer(business_name="C", offer_price="₱19.00 / kg"),
    ]
    summary = compute_dashboard_summary(buyers)
    assert summary.min_buying_price == Decimal("17.20")
    assert summary.max_buying_price == Decimal("19.00")


def test_compute_summary_empty_records() -> None:
    summary = compute_dashboard_summary([])
    assert summary.total_buyers == 0
    assert summary.active_buyers == 0
    assert summary.inactive_buyers == 0
    assert summary.buyers_with_offers == 0
    assert summary.buyers_without_offers == 0
    assert summary.count_per_business_type == {}
    assert summary.min_buying_price is None
    assert summary.max_buying_price is None


def test_compute_summary_missing_price_skipped_for_min_max() -> None:
    buyers = [
        _buyer(business_name="A", offer_price="₱18.50 / kg"),
        _buyer(business_name="B", offer_price=None),
        _buyer(business_name="C", offer_price="invalid price"),
        _buyer(business_name="D", offer_price="₱15.00 / kg"),
    ]
    summary = compute_dashboard_summary(buyers)
    # Missing/invalid prices skipped; only valid prices considered
    assert summary.min_buying_price == Decimal("15.00")
    assert summary.max_buying_price == Decimal("18.50")


def test_compute_summary_all_prices_missing() -> None:
    buyers = [
        _buyer(business_name="A", offer_price=None),
        _buyer(business_name="B", offer_price=None),
    ]
    summary = compute_dashboard_summary(buyers)
    assert summary.min_buying_price is None
    assert summary.max_buying_price is None


def test_format_price() -> None:
    assert format_price(Decimal("18.50")) == "₱18.50 / kg"
    assert format_price(None) == "--"


def test_summary_is_dataclass() -> None:
    s = DashboardSummary(
        total_buyers=5,
        active_buyers=3,
        inactive_buyers=2,
        buyers_with_offers=4,
        buyers_without_offers=1,
        count_per_business_type={"Rice Mill": 5},
        min_buying_price=Decimal("17.00"),
        max_buying_price=Decimal("19.00"),
    )
    assert s.total_buyers == 5
    assert s.active_buyers == 3
    assert s.inactive_buyers == 2
    assert s.buyers_with_offers == 4
    assert s.buyers_without_offers == 1
    assert s.count_per_business_type == {"Rice Mill": 5}
    assert s.min_buying_price == Decimal("17.00")
    assert s.max_buying_price == Decimal("19.00")


def test_summary_updates_when_input_changes() -> None:
    """Verify the summary reflects different input records (no stale data)."""
    buyers_v1 = [_buyer(business_name="A"), _buyer(business_name="B")]
    summary_v1 = compute_dashboard_summary(buyers_v1)
    assert summary_v1.total_buyers == 2

    buyers_v2 = [_buyer(business_name="A"), _buyer(business_name="B"), _buyer(business_name="C")]
    summary_v2 = compute_dashboard_summary(buyers_v2)
    assert summary_v2.total_buyers == 3
    assert summary_v1.total_buyers != summary_v2.total_buyers


def test_summary_active_and_inactive_buyers() -> None:
    buyers = [
        _buyer(business_name="A", active=True),
        _buyer(business_name="B", active=True),
        _buyer(business_name="C", active=False),
        _buyer(business_name="D", active=False),
        _buyer(business_name="E", active=False),
    ]
    summary = compute_dashboard_summary(buyers)
    assert summary.active_buyers == 2
    assert summary.inactive_buyers == 3


def test_summary_unknown_business_type_when_empty() -> None:
    buyers = [
        _buyer(business_name="A", business_type=""),
        _buyer(business_name="B", business_type=""),
    ]
    summary = compute_dashboard_summary(buyers)
    assert "Unknown" in summary.count_per_business_type
    assert summary.count_per_business_type["Unknown"] == 2
