from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class PendingOffer:
    buyer_name: str
    business_type: str
    buying_price: str
    accepted_quantity: str
    payment_conditions: str
    submitted_at: str
    last_updated: str
    buyer_identifier: str | None = None
    requirements: str = ""
    offer_id: str | None = None
    buyer_profile_id: str | None = None
    status: str = "Pending Admin Verification"
    status_note: str = ""


@dataclass(frozen=True)
class ManagedOffer:
    buyer_name: str
    business_type: str
    status: str
    buying_price: str
    accepted_quantity: str
    last_updated: str
    payment_conditions: str = ""
    requirements: str = ""
    offer_id: str | None = None
    buyer_profile_id: str | None = None
    submitted_at: str | None = None
    status_note: str = ""
    buyer_identifier: str | None = None


SAMPLE_MANAGED_OFFERS = [
    ManagedOffer("Pili Rice Mill", "Rice Mill", "Verified", "₱18.50/kg", "500 kg", "Nov 19, 2026"),
    ManagedOffer("ABC Rice Trading", "Palay Trader", "Verified", "₱17.80/kg", "1,000 kg", "Nov 18, 2026"),
    ManagedOffer("Farmers Cooperative", "Cooperative", "Needs Confirmation", "₱17.20/kg", "800 kg", "Nov 17, 2026"),
    ManagedOffer("CamSur Rice Mill", "Rice Mill", "Inactive", "₱16.50/kg", "600 kg", "Nov 10, 2026"),
    ManagedOffer("Camarines Grain Trading", "Palay Trader", "Verified", "₱18.10/kg", "1,500 kg", "Nov 16, 2026"),
    ManagedOffer("San Isidro Palay Buyers", "Palay Trader", "Verified", "₱17.95/kg", "900 kg", "Nov 16, 2026"),
    ManagedOffer("Bicol Harvest Hub", "Cooperative", "Verified", "₱18.25/kg", "2,000 kg", "Nov 15, 2026"),
    ManagedOffer("Del Rosario Rice Center", "Rice Mill", "Verified", "₱18.00/kg", "1,200 kg", "Nov 15, 2026"),
    ManagedOffer("Golden Field Traders", "Palay Trader", "Verified", "₱17.75/kg", "750 kg", "Nov 14, 2026"),
    ManagedOffer("Naga Agricultural Supply", "Rice Mill", "Verified", "₱18.30/kg", "1,800 kg", "Nov 14, 2026"),
    ManagedOffer("Masbate Rice Buyers", "Palay Trader", "Verified", "₱17.60/kg", "1,100 kg", "Nov 13, 2026"),
    ManagedOffer("Sorsogon Grain Depot", "Rice Mill", "Verified", "₱18.05/kg", "950 kg", "Nov 13, 2026"),
    ManagedOffer("Nueva Caceres Trading", "Palay Trader", "Verified", "₱17.90/kg", "1,400 kg", "Nov 12, 2026"),
    ManagedOffer("San Miguel Palay Center", "Rice Mill", "Verified", "₱18.15/kg", "1,300 kg", "Nov 12, 2026"),
    ManagedOffer("Magarao Rice Traders", "Palay Trader", "Needs Confirmation", "₱17.40/kg", "850 kg", "Nov 11, 2026"),
    ManagedOffer("Bula Farmers Market", "Cooperative", "Needs Confirmation", "₱17.35/kg", "700 kg", "Nov 11, 2026"),
    ManagedOffer("Libmanan Grain Buyers", "Rice Mill", "Inactive", "₱16.75/kg", "650 kg", "Nov 09, 2026"),
]


@dataclass(frozen=True)
class AdminActivity:
    title: str
    description: str
    when: str


@dataclass(frozen=True)
class AdminBuyer:
    business_name: str
    business_type: str
    active: bool
    offer_status: str
    address: str = "Pili, Camarines Sur"
    contact_number: str = "09123456789"
    email: str = "example@gmail.com"
    offer_price: str | None = None
    accepted_quantity: str | None = None
    payment_conditions: str | None = None
    last_confirmation: str | None = None
    buyer_verification_status: str = "Verified"
    buyer_verification_reason: str = ""
    offer_submitted: bool = False
    account_identifier: str = ""
    offer_requirements: str | None = None
    buyer_profile_id: str | None = None
    geocoding_status: str = "pending"


def count_active_verified_offers(buyers: Sequence[AdminBuyer]) -> int:
    return sum(
        buyer.active
        and buyer.offer_submitted
        and buyer.offer_status.casefold() == "verified"
        and buyer.buyer_verification_status.casefold() == "verified"
        for buyer in buyers
    )


def search_buyers(buyers: Sequence[AdminBuyer], query: str) -> list[AdminBuyer]:
    needle = query.strip().casefold()
    if not needle:
        return list(buyers)

    return [
        buyer
        for buyer in buyers
        if any(
            needle in value.casefold()
            for value in (
                buyer.business_name,
                buyer.business_type,
                buyer.address,
                buyer.contact_number,
                buyer.email,
                buyer.offer_status,
                buyer.buyer_verification_status,
                buyer.account_identifier,
            )
        )
    ]


SAMPLE_BUYERS = [
    AdminBuyer(
        "ABC Traders", "Rice Trader", True, "Verified",
        offer_price="₱23.50 / kg",
        accepted_quantity="1,000 kg",
        payment_conditions="Cash upon weighing",
        last_confirmation="Nov 18, 2026 - 2:30 PM",
        offer_submitted=True,
    ),
    AdminBuyer(
        "DEF Traders", "Rice Trader", True, "Pending",
        "Naga City, Camarines Sur", "09123456780", "deftraders@example.com",
        "₱22.00 / kg", "2,000 kg", "Cash upon weighing", "Nov 17, 2026 - 11:15 AM",
        offer_submitted=True,
    ),
    AdminBuyer(
        "GHI Traders", "Rice Trader", False, "Inactive",
        "Pili, Camarines Sur", "09123456781", "ghitraders@example.com",
        offer_submitted=False,
    ),
]


SAMPLE_PENDING_OFFERS = [
    PendingOffer(
        buyer_name="Pili Rice Mill",
        business_type="Rice Mill",
        buying_price="₱18.50 / kg",
        accepted_quantity="500 kg",
        payment_conditions="Cash on Delivery",
        submitted_at="Nov 19, 2026 • 10:24 AM",
        last_updated="Nov 19, 2026 • 10:24 AM",
    ),
    PendingOffer(
        buyer_name="ABC Rice Trading",
        business_type="Palay Trader",
        buying_price="₱20.00 / kg",
        accepted_quantity="1,200 kg",
        payment_conditions="Cash upon weighing",
        submitted_at="Nov 18, 2026 • 2:10 PM",
        last_updated="Nov 18, 2026 • 2:10 PM",
    ),
    PendingOffer(
        buyer_name="Farmers Cooperative",
        business_type="Cooperative",
        buying_price="₱19.25 / kg",
        accepted_quantity="2,000 kg",
        payment_conditions="Bank transfer",
        submitted_at="Nov 17, 2026 • 9:05 AM",
        last_updated="Nov 17, 2026 • 9:05 AM",
    ),
]

SAMPLE_ACTIVITIES = [
    AdminActivity(
        "New offer submitted",
        "A buyer submitted an updated palay purchasing offer.",
        "3 hours ago",
    ),
    AdminActivity(
        "Offer verified",
        "An offer was approved by the administrator.",
        "3 hours ago",
    ),
]
