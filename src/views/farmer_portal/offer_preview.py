from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime


PENDING_ADMIN_VERIFICATION = "Pending Admin Verification"
VERIFIED = "Verified"
NEEDS_CONFIRMATION = "Needs Confirmation"
REJECTED = "Rejected"

_STATUS_NOTES = {
    PENDING_ADMIN_VERIFICATION: "Visible to farmers once verified.",
    VERIFIED: "Approved and visible to farmers.",
    NEEDS_CONFIRMATION: (
        "Returned for correction. Update and resubmit for admin verification."
    ),
    REJECTED: "Offer rejected.",
}


@dataclass(frozen=True)
class PreviewOffer:
    buyer_identifier: str
    buying_price: str
    accepted_quantity: str
    payment_method: str
    requirements: str
    status: str
    status_note: str
    submitted_at: str
    last_updated: str


_OFFERS: dict[str, PreviewOffer] = {}


def _key(buyer_identifier: str) -> str:
    key = buyer_identifier.strip().casefold()
    if not key:
        raise ValueError("A buyer account identifier is required.")
    return key


def _timestamp() -> str:
    return datetime.now().strftime("%b %d, %Y • %I:%M %p")


def get_offer(buyer_identifier: str) -> PreviewOffer | None:
    return _OFFERS.get(_key(buyer_identifier))


def all_offers() -> tuple[PreviewOffer, ...]:
    return tuple(_OFFERS.values())


def save_offer(
    buyer_identifier: str,
    *,
    buying_price: str,
    accepted_quantity: str,
    payment_method: str,
    requirements: str,
) -> PreviewOffer:
    key = _key(buyer_identifier)
    now = _timestamp()
    offer = PreviewOffer(
        buyer_identifier=buyer_identifier.strip(),
        buying_price=buying_price.strip(),
        accepted_quantity=accepted_quantity.strip(),
        payment_method=payment_method.strip(),
        requirements=requirements.strip(),
        status=PENDING_ADMIN_VERIFICATION,
        status_note=_STATUS_NOTES[PENDING_ADMIN_VERIFICATION],
        submitted_at=now,
        last_updated=now,
    )
    _OFFERS[key] = offer
    return offer


def set_offer_status(
    buyer_identifier: str,
    status: str,
    status_note: str | None = None,
) -> PreviewOffer:
    if status not in _STATUS_NOTES:
        raise ValueError(f"Unsupported purchasing-offer status: {status}")
    key = _key(buyer_identifier)
    offer = _OFFERS.get(key)
    if offer is None:
        raise KeyError(f"No purchasing offer exists for buyer {buyer_identifier!r}.")
    updated = replace(
        offer,
        status=status,
        status_note=(status_note or "").strip() if status == REJECTED else _STATUS_NOTES[status],
        last_updated=_timestamp(),
    )
    _OFFERS[key] = updated
    return updated
