from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class Buyer:
    name: str
    location: str
    distance: str
    payment: str
    price: str
    accepted_quantity: str
    payment_description: str
    description: str
    status: str
    last_confirmed: str
    phone_number: str
    verified: bool = True
    buyer_profile_id: str | None = None
    offer_id: str | None = None
    business_type: str = ""
    requirements: str = ""
    buyer_verification_status: str | None = None
    is_active: bool | None = None
    offer_verification_status: str | None = None
    is_current: bool | None = None
    is_sample: bool = True
    latitude: float | None = None
    longitude: float | None = None
    geocoding_status: str | None = None
    distance_km: float | None = None
    price_per_kg: Decimal | float | int | None = None
    comparison_rank: int | None = None
    comparison_score: float | None = None
