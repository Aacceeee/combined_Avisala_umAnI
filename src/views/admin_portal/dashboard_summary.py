from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from data.admin_portal.data import AdminBuyer


@dataclass(frozen=True)
class DashboardSummary:
    total_buyers: int
    active_buyers: int
    inactive_buyers: int
    buyers_with_offers: int
    buyers_without_offers: int
    count_per_business_type: dict[str, int]
    min_buying_price: Decimal | None
    max_buying_price: Decimal | None


def compute_dashboard_summary(buyers: Sequence[AdminBuyer]) -> DashboardSummary:
    """Compute summary statistics from buyer records.

    All values are derived purely from the input buyer records. No database
    queries are performed here. Missing or invalid optional values are handled
    safely: missing prices are skipped for min/max calculations rather than
    treated as zero.
    """
    total_buyers = len(buyers)
    active_buyers = sum(1 for b in buyers if b.active)
    inactive_buyers = total_buyers - active_buyers
    buyers_with_offers = sum(1 for b in buyers if b.offer_submitted)
    buyers_without_offers = total_buyers - buyers_with_offers

    count_per_business_type: dict[str, int] = {}
    for b in buyers:
        key = b.business_type or "Unknown"
        count_per_business_type[key] = count_per_business_type.get(key, 0) + 1

    prices: list[Decimal] = []
    for b in buyers:
        if b.offer_price is None:
            continue
        try:
            price = Decimal(str(b.offer_price).replace("₱", "").replace("/ kg", "").strip())
        except (InvalidOperation, ValueError, TypeError):
            continue
        if price.is_finite() and price > 0:
            prices.append(price)

    min_buying_price = min(prices) if prices else None
    max_buying_price = max(prices) if prices else None

    return DashboardSummary(
        total_buyers=total_buyers,
        active_buyers=active_buyers,
        inactive_buyers=inactive_buyers,
        buyers_with_offers=buyers_with_offers,
        buyers_without_offers=buyers_without_offers,
        count_per_business_type=count_per_business_type,
        min_buying_price=min_buying_price,
        max_buying_price=max_buying_price,
    )


def format_price(value: Decimal | None) -> str:
    """Format a price for display, or return '--' when unavailable."""
    if value is None:
        return "--"
    return f"₱{value:,.2f} / kg"
