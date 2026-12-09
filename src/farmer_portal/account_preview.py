"""In-memory sample identities used to preview portal data without signing in."""

from dataclasses import dataclass


PREVIEW_PASSWORD = "Preview-Only-123"
PENDING_VERIFICATION = "Pending Verification"
VERIFIED = "Verified"
REJECTED = "Rejected"
BUYER_VERIFICATION_STATUSES = (PENDING_VERIFICATION, VERIFIED, REJECTED)


@dataclass
class PreviewAccount:
    role: str
    identifier: str
    verification_status: str = VERIFIED
    business_name: str = ""
    business_type: str = ""
    address: str = ""
    contact_number: str = ""
    email: str = ""
    username: str = ""
    full_name: str = ""
    verification_reason: str = ""
    active: bool = True
    password: str = PREVIEW_PASSWORD


ACCOUNTS: dict[str, PreviewAccount] = {
    "farmer.preview": PreviewAccount(
        "farmer",
        "farmer.preview",
        full_name="Preview Farmer",
    ),
    "buyer.preview": PreviewAccount(
        "buyer",
        "buyer.preview",
        business_name="Preview Buyer",
        business_type="Rice Trader",
        verification_status=VERIFIED,
    ),
    "admin.preview": PreviewAccount(
        "admin",
        "admin.preview",
        full_name="System Administrator",
    ),
}

REGISTERED_BUYERS: list[PreviewAccount] = []


def set_buyer_verification(identifier: str, status: str, reason: str = "") -> None:
    account = find_account(identifier)
    if account is not None and account.role == "buyer":
        if status not in BUYER_VERIFICATION_STATUSES:
            raise ValueError(f"Unsupported buyer verification status: {status}")
        account.verification_status = status
        account.verification_reason = reason if status == REJECTED else ""


def set_buyer_active(identifier: str, active: bool) -> bool:
    account = find_account(identifier)
    if account is None or account.role != "buyer":
        return False
    account.active = active
    return True


def find_account(identifier: str) -> PreviewAccount | None:
    normalized = identifier.strip().casefold()
    return next(
        (
            account
            for account in ACCOUNTS.values()
            if account.identifier.casefold() == normalized
            or account.username.casefold() == normalized
            or account.email.casefold() == normalized
        ),
        None,
    )