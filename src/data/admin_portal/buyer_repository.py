from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import replace
from decimal import Decimal, InvalidOperation
from typing import Protocol

from supabase import Client

from security.audit_logging import record_permission_denial
from data.admin_portal.data import AdminBuyer, PendingOffer
from services.encryption_client import (
    EncryptionServiceUnavailable,
    encryption_service_configured,
    get_authorized_contact_number,
    update_authorized_contact_number,
)


class BuyerRepository(Protocol):
    def list_buyers(self) -> list[AdminBuyer]: ...

    def add_buyer(self, buyer: AdminBuyer) -> None: ...

    def update_buyer(self, previous: AdminBuyer, updated: AdminBuyer) -> None: ...

    def set_buyer_active(
        self, buyer_profile_id: str | None, active: bool
    ) -> None: ...


class InMemoryBuyerRepository:
    """Temporary adapter until the persistent repository is ready."""

    def __init__(self, buyers: Iterable[AdminBuyer] = ()) -> None:
        self._buyers = list(buyers)

    def list_buyers(self) -> list[AdminBuyer]:
        return list(self._buyers)

    def add_buyer(self, buyer: AdminBuyer) -> None:
        identity = _buyer_identity(buyer)
        if not identity[1]:
            raise ValueError("A buyer needs an account identifier or email.")
        if any(_buyer_identity(existing) == identity for existing in self._buyers):
            raise ValueError("A buyer with that account identifier or email already exists.")
        self._buyers.append(buyer)

    def update_buyer(self, previous: AdminBuyer, updated: AdminBuyer) -> None:
        previous_identity = _buyer_identity(previous)
        index = next(
            (
                index
                for index, buyer in enumerate(self._buyers)
                if _buyer_identity(buyer) == previous_identity
            ),
            None,
        )
        if index is None:
            raise KeyError("The buyer record no longer exists.")

        updated_identity = _buyer_identity(updated)
        if not updated_identity[1]:
            raise ValueError("A buyer needs an account identifier or email.")
        if any(
            other_index != index and _buyer_identity(buyer) == updated_identity
            for other_index, buyer in enumerate(self._buyers)
        ):
            raise ValueError("A buyer with that account identifier or email already exists.")

        self._buyers[index] = updated

    def set_buyer_active(
        self, buyer_profile_id: str | None, active: bool
    ) -> None:
        if not buyer_profile_id:
            raise ValueError("A buyer profile ID is required to change activation.")
        if not isinstance(active, bool):
            raise ValueError("Buyer activation must be a boolean.")

        index = next(
            (
                index
                for index, buyer in enumerate(self._buyers)
                if buyer.buyer_profile_id == buyer_profile_id
            ),
            None,
        )
        if index is None:
            raise KeyError("The buyer profile record was not found.")

        self._buyers[index] = replace(self._buyers[index], active=active)


def _buyer_identity(buyer: AdminBuyer) -> tuple[str, str]:
    identifier = buyer.account_identifier.strip().casefold()
    if identifier:
        return "account", identifier
    return "email", buyer.email.strip().casefold()


_OFFER_STATUS_MAP = {
    "Pending Admin Verification": "Pending",
    "Verified": "Verified",
    "Needs Confirmation": "Needs Confirmation",
    "Rejected": "Rejected",
    "Inactive": "Inactive",
}
_ADMIN_OFFER_STATUSES = {
    "Pending Admin Verification",
    "Verified",
    "Needs Confirmation",
    "Rejected",
    "Inactive",
}


def _format_offer_price(value: object) -> str | None:
    if value is None:
        return None
    return f"₱{float(value):,.2f} / kg"


def _format_accepted_quantity(value: object) -> str | None:
    if value is None:
        return None
    return f"{int(value):,} kg"


def _map_admin_buyer(record: Mapping[str, object]) -> AdminBuyer:
    user_id = record["user_id"]
    if user_id is None:
        raise ValueError("admin_list_buyers returned a buyer without user_id.")

    is_active = record["is_active"]
    if not isinstance(is_active, bool):
        raise ValueError("admin_list_buyers returned an invalid is_active value.")

    has_offer = record.get("offer_id") is not None
    if has_offer:
        offer_status = record.get("offer_status")
        try:
            offer_status = _OFFER_STATUS_MAP[offer_status]
        except KeyError:
            raise ValueError(
                f"admin_list_buyers returned an unsupported offer status: {offer_status!r}."
            ) from None
        offer_price = _format_offer_price(record.get("buying_price_per_kg"))
        accepted_quantity = _format_accepted_quantity(
            record.get("max_accepted_quantity_kg")
        )
        payment_conditions = record.get("payment_method")
        offer_requirements = record.get("requirements")
    else:
        offer_status = "No Offer"
        offer_price = None
        accepted_quantity = None
        payment_conditions = None
        offer_requirements = None

    return AdminBuyer(
        business_name=record["business_name"],
        business_type=record["business_type"],
        active=is_active,
        offer_status=offer_status,
        address=record.get("address") or "",
        contact_number=record.get("contact_number") or "",
        email=record.get("email") or "",
        offer_price=offer_price,
        accepted_quantity=accepted_quantity,
        payment_conditions=payment_conditions,
        buyer_verification_status=record["verification_status"],
        buyer_verification_reason=record.get("rejection_reason") or "",
        offer_submitted=has_offer,
        account_identifier=str(user_id),
        offer_requirements=offer_requirements,
        buyer_profile_id=(
            str(record["buyer_profile_id"])
            if record.get("buyer_profile_id") is not None
            else None
        ),
        geocoding_status=record.get("geocoding_status") or "pending",
    )


def _map_admin_offer(record: Mapping[str, object]) -> PendingOffer:
    offer_id = record.get("offer_id")
    if offer_id is None or not str(offer_id):
        raise ValueError("admin_list_buyers returned an offer without offer_id.")

    buyer_profile_id = record.get("buyer_profile_id")
    status = record.get("offer_status")
    if status not in _ADMIN_OFFER_STATUSES:
        raise ValueError(
            f"admin_list_buyers returned an unsupported offer status: {status!r}."
        )

    try:
        buying_price = Decimal(str(record["buying_price_per_kg"]))
        accepted_quantity = Decimal(str(record["max_accepted_quantity_kg"]))
    except (InvalidOperation, KeyError, TypeError, ValueError) as error:
        raise ValueError(
            "admin_list_buyers returned invalid offer price or quantity."
        ) from error
    if not buying_price.is_finite() or not accepted_quantity.is_finite():
        raise ValueError(
            "admin_list_buyers returned invalid offer price or quantity."
        )

    submitted_at = record.get("submitted_at")
    quantity_text = format(accepted_quantity, ",f")
    if "." in quantity_text:
        quantity_text = quantity_text.rstrip("0").rstrip(".")
    return PendingOffer(
        buyer_name=str(record.get("business_name") or ""),
        business_type=str(record.get("business_type") or ""),
        buying_price=f"₱{buying_price:,.2f} / kg",
        accepted_quantity=f"{quantity_text} kg",
        payment_conditions=str(record.get("payment_method") or ""),
        submitted_at=str(submitted_at) if submitted_at is not None else "",
        last_updated="",
        requirements=str(record.get("requirements") or ""),
        offer_id=str(offer_id),
        buyer_profile_id=(
            str(buyer_profile_id) if buyer_profile_id is not None else None
        ),
        status=str(status),
        status_note=str(record.get("status_note") or ""),
    )


class UserAccessLoadError(RuntimeError):
    """A safe, actionable error message for loading Admin account records."""


class SupabaseBuyerRepository:
    def __init__(self, supabase: Client) -> None:
        self._supabase = supabase

    @staticmethod
    def _user_access_load_error(error: Exception) -> UserAccessLoadError:
        status = getattr(error, "status", None)
        if status == 404:
            message = (
                "The configured Supabase project returned HTTP 404 for the "
                "admin-user-management Edge Function. Verify that SUPABASE_URL points "
                "to the intended project and that the function is deployed there."
            )
        elif status in (401, 403):
            message = (
                "The account list request was not authorized. Sign in as an active "
                "Admin and verify the admin.users.read permission."
            )
        elif isinstance(status, int) and status >= 500:
            message = (
                f"The user-management service failed (HTTP {status}). Verify that "
                "admin_list_user_access is installed and inspect the Edge Function logs."
            )
        else:
            message = (
                "The account list could not reach the user-management service. "
                "Check the connection and Edge Function deployment."
            )
        return UserAccessLoadError(message)

    @property
    def supabase(self) -> Client:
        return self._supabase

    def _execute_admin_rpc(
        self,
        function_name: str,
        parameters: Mapping[str, object] | None,
        permission: str,
        resource: str,
        resource_id: str | None = None,
    ):
        try:
            query = (
                self._supabase.rpc(function_name, parameters)
                if parameters is not None
                else self._supabase.rpc(function_name)
            )
            return query.execute()
        except Exception as error:
            if (
                getattr(error, "code", None) == "42501"
                or "42501" in str(error)
            ):
                record_permission_denial(
                    self._supabase,
                    permission,
                    resource,
                    resource_id,
                )
            raise

    def _list_admin_buyer_records(self) -> list[Mapping[str, object]]:
        response = self._execute_admin_rpc(
            "admin_list_buyers",
            None,
            "admin.buyer_records.read",
            "buyer_profiles",
        )
        records = response.data
        if not isinstance(records, list):
            raise TypeError("admin_list_buyers returned an invalid response.")
        if any(not isinstance(record, Mapping) for record in records):
            raise TypeError("admin_list_buyers returned an invalid buyer record.")
        return records

    def list_user_access(self) -> list[Mapping[str, object]]:
        try:
            result = self._supabase.functions.invoke(
                "admin-user-management",
                {"body": {"action": "list"}, "responseType": "json"},
            )
        except Exception as error:
            raise self._user_access_load_error(error) from None
        if not isinstance(result, Mapping) or result.get("status") != "success":
            message = result.get("message") if isinstance(result, Mapping) else None
            if message == "This action is not permitted.":
                safe_message = (
                    "The account list request was not authorized. Verify the active "
                    "Admin session and admin.users.read permission."
                )
            elif message == "Unable to verify this account's permissions.":
                safe_message = (
                    "The service could not verify Admin permissions. Verify that the "
                    "permission-check database functions are installed."
                )
            elif message == "User access records could not be loaded.":
                safe_message = (
                    "The account-list database function failed. Verify that "
                    "admin_list_user_access is installed and inspect the Edge Function logs."
                )
            else:
                safe_message = (
                    "The user-management service returned an unsuccessful response."
                )
            raise UserAccessLoadError(safe_message)
        users = result.get("users")
        if not isinstance(users, list) or any(
            not isinstance(user, Mapping) for user in users
        ):
            raise UserAccessLoadError(
                "The user-management service returned an invalid account list."
            )
        return users

    def manage_user_access(self, action: str, **values: object) -> Mapping[str, object]:
        result = self._supabase.functions.invoke(
            "admin-user-management",
            {
                "body": {"action": action, **values},
                "responseType": "json",
            },
        )
        if not isinstance(result, Mapping) or result.get("status") != "success":
            message = result.get("message") if isinstance(result, Mapping) else None
            raise RuntimeError(message or "The user-access change was rejected.")
        return result

    def reset_user_password(self, user_id: str) -> Mapping[str, object]:
        if not user_id.strip():
            raise ValueError("A user ID is required for password reset.")
        return self.manage_user_access("reset_password", user_id=user_id)

    def list_buyers(self) -> list[AdminBuyer]:
        buyers = [
            _map_admin_buyer(record)
            for record in self._list_admin_buyer_records()
        ]
        if not encryption_service_configured():
            return [replace(buyer, contact_number="") for buyer in buyers]

        authorized_buyers = []
        for buyer in buyers:
            if not buyer.buyer_profile_id:
                authorized_buyers.append(replace(buyer, contact_number=""))
                continue
            try:
                contact_number = get_authorized_contact_number(
                    self._supabase,
                    buyer.buyer_profile_id,
                )
            except (EncryptionServiceUnavailable, ValueError):
                contact_number = ""
            authorized_buyers.append(
                replace(buyer, contact_number=contact_number)
            )
        return authorized_buyers

    def list_offers(self) -> list[PendingOffer]:
        return [
            _map_admin_offer(record)
            for record in self._list_admin_buyer_records()
            if record.get("offer_id") is not None
        ]

    def review_buyer(
        self,
        buyer_profile_id: str | None,
        new_status: str,
        reason: str = "",
    ) -> None:
        if not buyer_profile_id:
            raise ValueError("A buyer profile ID is required for verification.")
        if new_status not in {"Verified", "Rejected"}:
            raise ValueError(f"Unsupported buyer verification status: {new_status}.")
        if new_status == "Rejected" and not reason.strip():
            raise ValueError("A rejection reason is required.")

        self._execute_admin_rpc(
            "admin_review_buyer",
            {
                "target_buyer_id": buyer_profile_id,
                "new_status": new_status,
                "reason": reason.strip() if new_status == "Rejected" else "",
            },
            "admin.buyer_verification.review",
            "buyer_profiles",
            buyer_profile_id,
        )

    def set_buyer_active(
        self, buyer_profile_id: str | None, active: bool
    ) -> None:
        if not buyer_profile_id:
            raise ValueError("A buyer profile ID is required to change activation.")
        if not isinstance(active, bool):
            raise ValueError("Buyer activation must be a boolean.")

        self._execute_admin_rpc(
            "admin_set_buyer_active",
            {
                "target_buyer_id": buyer_profile_id,
                "new_is_active": active,
            },
            "admin.buyer_accounts.activate",
            "buyer_profiles",
            buyer_profile_id,
        )

    def review_offer(
        self,
        offer_id: str | None,
        new_status: str,
        note: str | None = None,
    ) -> None:
        if not offer_id:
            raise ValueError("An offer ID is required for offer review.")
        if new_status not in {"Verified", "Needs Confirmation", "Rejected"}:
            raise ValueError(f"Unsupported offer review status: {new_status}.")
        if new_status == "Rejected" and not (note or "").strip():
            raise ValueError("A rejection reason is required.")

        self._execute_admin_rpc(
            "admin_review_offer",
            {
                "target_offer_id": offer_id,
                "new_status": new_status,
                "note": (note or "").strip() if new_status == "Rejected" else note,
            },
            "admin.buyer_offers.review",
            "buyer_offers",
            offer_id,
        )

    def add_buyer(self, buyer: AdminBuyer) -> None:
        raise NotImplementedError(
            "Adding buyers through Supabase is not supported by the current RPC."
        )

    def update_buyer(self, previous: AdminBuyer, updated: AdminBuyer) -> None:
        buyer_profile_id = previous.buyer_profile_id
        if not buyer_profile_id or updated.buyer_profile_id != buyer_profile_id:
            raise ValueError("A buyer profile ID is required to update buyer details.")

        contact_service_available = encryption_service_configured()
        if contact_service_available:
            try:
                update_authorized_contact_number(
                    self._supabase,
                    buyer_profile_id,
                    updated.contact_number.strip(),
                )
            except (EncryptionServiceUnavailable, ValueError) as error:
                raise RuntimeError(
                    "The buyer contact number could not be encrypted."
                ) from error
        elif updated.contact_number.strip() != previous.contact_number.strip():
            raise RuntimeError(
                "Secure contact storage is not configured; the buyer contact number was not changed."
            )

        values = {
            "business_name": updated.business_name.strip(),
            "business_type": updated.business_type.strip(),
            "address": updated.address.strip(),
            "email": updated.email.strip(),
        }
        if not all(values.values()):
            raise ValueError("Complete all required buyer information.")
        email_parts = values["email"].rsplit("@", 1)
        if len(email_parts) != 2 or not email_parts[0] or "." not in email_parts[1]:
            raise ValueError("Enter a valid email address.")

        result = self._supabase.functions.invoke(
            "admin-update-buyer",
            {
                "body": {
                    "buyer_profile_id": buyer_profile_id,
                    **values,
                },
                "responseType": "json",
            },
        )
        if not isinstance(result, Mapping) or result.get("status") != "success":
            message = (
                result.get("message")
                if isinstance(result, Mapping)
                else None
            )
            raise RuntimeError(message or "Buyer details could not be updated.")
