import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "views" / "farmer_portal"))

import flet as ft

from data.admin_portal.data import AdminActivity, AdminBuyer
from views.admin_portal.dashboard import (
    mobile_screen,
    _stat_card,
    _summary_table_desktop,
    _summary_table_mobile,
)
from views.admin_portal.dashboard_summary import compute_dashboard_summary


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


def test_compact_stat_cards_have_equal_dimensions_with_optional_view_all() -> None:
    def callback(_event) -> None:
        pass

    cards = [
        _stat_card(1, "Verified Buyers", 12, compact=True, on_view_all=callback),
        _stat_card(1, "Pending Verification", 2, compact=True),
        _stat_card(1, "Active Verified Offers", 24, compact=True, on_view_all=callback),
        _stat_card(1, "Inactive Buyers", 1, compact=True),
    ]

    assert {card.height for card in cards} == {76}
    assert all(card.expand is True for card in cards)


def test_mobile_recent_activity_cards_stretch_to_equal_width() -> None:
    screen = mobile_screen(
        1,
        activities=[
            AdminActivity("New offer submitted", "Buyer submitted a new offer.", "3 hours ago"),
            AdminActivity("Offer verified", "Offer verified by the administrator.", "3 hours ago"),
        ],
    )

    def find_recent_activity(control):
        if (
            isinstance(control, ft.Column)
            and any(
                isinstance(child, ft.Text) and child.value == "Recent Activity"
                for child in control.controls
            )
        ):
            return control
        content = getattr(control, "content", None)
        if content is not None:
            found = find_recent_activity(content)
            if found is not None:
                return found
        for child in getattr(control, "controls", ()) or ():
            found = find_recent_activity(child)
            if found is not None:
                return found
        return None

    section = find_recent_activity(screen)
    assert section is not None
    assert section.horizontal_alignment == ft.CrossAxisAlignment.STRETCH


def _find_datatable(control):
    """Walk the control tree and return the first ft.DataTable found."""
    if isinstance(control, ft.DataTable):
        return control
    content = getattr(control, "content", None)
    if content is not None:
        result = _find_datatable(content)
        if result is not None:
            return result
    for child in getattr(control, "controls", ()) or ():
        result = _find_datatable(child)
        if result is not None:
            return result
    return None


def _table_texts(control) -> set[str]:
    """Collect all Text values from a control tree, including DataTable cells."""
    found = set()
    if isinstance(control, ft.Text) and isinstance(control.value, str):
        found.add(control.value)
    content = getattr(control, "content", None)
    if content is not None:
        found.update(_table_texts(content))
    for child in getattr(control, "controls", ()) or ():
        found.update(_table_texts(child))
    # Walk DataTable rows and cells
    if isinstance(control, ft.DataTable):
        for row in control.rows:
            for cell in row.cells:
                cell_content = getattr(cell, "content", None)
                if cell_content is not None:
                    found.update(_table_texts(cell_content))
    return found


def test_desktop_summary_table_renders_datatable() -> None:
    buyers = [
        _buyer(business_name="A", business_type="Rice Mill", active=True, offer_submitted=True, offer_price="₱18.50 / kg"),
        _buyer(business_name="B", business_type="Palay Trader", active=False, offer_submitted=False, offer_price="₱17.20 / kg"),
    ]
    summary = compute_dashboard_summary(buyers)
    table = _summary_table_desktop(1.0, summary)

    datatable = _find_datatable(table)
    assert datatable is not None, "Summary should render an ft.DataTable"

    texts = _table_texts(datatable)
    assert "Registered Buyers" in texts
    assert "Active Buyers" in texts
    assert "Inactive Buyers" in texts
    assert "Buyers With Offers" in texts
    assert "Buyers Without Offers" in texts
    assert "Min Buying Price" in texts
    assert "Max Buying Price" in texts
    assert "Business Type: Rice Mill" in texts
    assert "Business Type: Palay Trader" in texts


def test_desktop_summary_table_values_are_computed() -> None:
    buyers = [
        _buyer(business_name="A", business_type="Rice Mill", active=True, offer_submitted=True, offer_price="₱18.50 / kg"),
        _buyer(business_name="B", business_type="Cooperative", active=False, offer_submitted=False, offer_price="₱15.00 / kg"),
    ]
    summary = compute_dashboard_summary(buyers)
    table = _summary_table_desktop(1.0, summary)

    datatable = _find_datatable(table)
    assert datatable is not None

    texts = _table_texts(datatable)
    assert "2" in texts  # total buyers value
    assert "1" in texts  # active buyers value
    assert "1" in texts  # inactive buyers value
    assert "1" in texts  # buyers with offers value
    assert "1" in texts  # buyers without offers value


def test_mobile_summary_renders_computed_values() -> None:
    buyers = [
        _buyer(business_name="A", business_type="Rice Mill", active=True, offer_submitted=True, offer_price="₱20.00 / kg"),
    ]
    summary = compute_dashboard_summary(buyers)
    table = _summary_table_mobile(1.0, summary)

    texts = _table_texts(table)
    assert "Registered Buyers" in texts
    assert "1" in texts  # total
    assert "Min Buying Price" in texts
    assert "₱20.00 / kg" in texts


def test_empty_summary_renders_datatable() -> None:
    summary = compute_dashboard_summary([])
    table = _summary_table_desktop(1.0, summary)

    datatable = _find_datatable(table)
    assert datatable is not None
    assert len(datatable.rows) == 7  # 7 fixed rows, 0 business type rows


def test_summary_updates_when_records_change() -> None:
    """Verify the summary DataTable reflects different input records."""
    buyers_v1 = [_buyer(business_name="A")]
    summary_v1 = compute_dashboard_summary(buyers_v1)
    table_v1 = _summary_table_desktop(1.0, summary_v1)
    datatable_v1 = _find_datatable(table_v1)
    texts_v1 = _table_texts(datatable_v1)
    assert "1" in texts_v1

    buyers_v2 = [_buyer(business_name="A"), _buyer(business_name="B"), _buyer(business_name="C")]
    summary_v2 = compute_dashboard_summary(buyers_v2)
    table_v2 = _summary_table_desktop(1.0, summary_v2)
    datatable_v2 = _find_datatable(table_v2)
    texts_v2 = _table_texts(datatable_v2)
    assert "3" in texts_v2
    assert texts_v1 != texts_v2
