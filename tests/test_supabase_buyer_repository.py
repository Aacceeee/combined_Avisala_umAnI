from unittest.mock import Mock

import pytest

from data.admin_portal.buyer_repository import (
    SupabaseBuyerRepository,
    UserAccessLoadError,
)
from data.admin_portal.data import AdminBuyer


def _client_with_records(records: list[dict[str, object]]) -> Mock:
    client = Mock()
    client.rpc.return_value.execute.return_value.data = records
    return client


def _buyer_record(**overrides: object) -> dict[str, object]:
    record: dict[str, object] = {
        "buyer_profile_id": "buyer-profile-id",
        "user_id": "auth-user-id",
        "business_name": "Pili Rice Mill",
        "business_type": "Rice Mill",
        "address": "Pili, Camarines Sur",
        "contact_number": "09123456789",
        "verification_status": "Pending Verification",
        "rejection_reason": "",
        "is_active": True,
        "email": "pili@example.com",
        "offer_id": "offer-id",
        "offer_status": "Pending Admin Verification",
        "buying_price_per_kg": 23.5,
        "max_accepted_quantity_kg": 2500,
        "payment_method": "Cash upon weighing",
        "requirements": "Clean and dry palay",
        "submitted_at": "2026-12-03T10:00:00Z",
        "status_note": "Awaiting review",
    }
    record.update(overrides)
    return record


def test_list_buyers_invokes_admin_list_buyers_rpc() -> None:
    client = _client_with_records([])

    SupabaseBuyerRepository(client).list_buyers()

    client.rpc.assert_called_once_with("admin_list_buyers")
    client.rpc.return_value.execute.assert_called_once_with()


def test_list_buyers_maps_geocoding_status_from_rpc(monkeypatch) -> None:
    client = _client_with_records(
        [_buyer_record(geocoding_status="success")]
    )
    monkeypatch.setattr(
        "data.admin_portal.buyer_repository.encryption_service_configured",
        lambda: False,
    )

    buyers = SupabaseBuyerRepository(client).list_buyers()

    assert buyers[0].geocoding_status == "success"


def test_list_user_access_uses_permission_checked_management_function() -> None:
    client = Mock()
    client.functions.invoke.return_value = {
        "status": "success",
        "users": [{"user_id": "user-1", "role_keys": ["admin"]}],
    }

    users = SupabaseBuyerRepository(client).list_user_access()

    assert users == [{"user_id": "user-1", "role_keys": ["admin"]}]
    client.functions.invoke.assert_called_once_with(
        "admin-user-management",
        {"body": {"action": "list"}, "responseType": "json"},
    )


@pytest.mark.parametrize(
    ("status", "expected_message"),
    [
        (404, "configured Supabase project returned HTTP 404"),
        (403, "not authorized"),
        (500, "admin_list_user_access is installed"),
    ],
)
def test_list_user_access_reports_actionable_http_errors(
    status: int,
    expected_message: str,
) -> None:
    client = Mock()
    error = RuntimeError("sensitive underlying response")
    error.status = status
    client.functions.invoke.side_effect = error

    with pytest.raises(UserAccessLoadError, match=expected_message) as raised:
        SupabaseBuyerRepository(client).list_user_access()

    assert "sensitive underlying response" not in str(raised.value)
    if status == 404:
        assert "SUPABASE_URL" in str(raised.value)
        assert "deployed there" in str(raised.value)


@pytest.mark.parametrize(
    ("message", "expected_message"),
    [
        ("This action is not permitted.", "not authorized"),
        (
            "Unable to verify this account's permissions.",
            "permission-check database functions",
        ),
        (
            "User access records could not be loaded.",
            "admin_list_user_access is installed",
        ),
    ],
)
def test_list_user_access_explains_known_service_failures(
    message: str,
    expected_message: str,
) -> None:
    client = Mock()
    client.functions.invoke.return_value = {
        "status": "failed",
        "message": message,
    }

    with pytest.raises(UserAccessLoadError, match=expected_message):
        SupabaseBuyerRepository(client).list_user_access()


def test_list_user_access_rejects_malformed_records_without_suppressing_error() -> None:
    client = Mock()
    client.functions.invoke.return_value = {
        "status": "success",
        "users": [{"user_id": "user-1"}, "not-an-account"],
    }

    with pytest.raises(UserAccessLoadError, match="invalid account list"):
        SupabaseBuyerRepository(client).list_user_access()


def test_reset_user_password_uses_permission_checked_management_function() -> None:
    client = Mock()
    client.functions.invoke.return_value = {
        "status": "success",
        "message": "The password reset email was sent.",
    }

    result = SupabaseBuyerRepository(client).reset_user_password("user-1")

    assert result["status"] == "success"
    client.functions.invoke.assert_called_once_with(
        "admin-user-management",
        {
            "body": {"action": "reset_password", "user_id": "user-1"},
            "responseType": "json",
        },
    )


def test_reset_user_password_requires_a_target_id() -> None:
    client = Mock()

    with pytest.raises(ValueError, match="user ID"):
        SupabaseBuyerRepository(client).reset_user_password(" ")

    client.functions.invoke.assert_not_called()


def test_review_buyer_calls_rpc_with_profile_id_and_clears_approval_reason() -> None:
    client = _client_with_records([])

    SupabaseBuyerRepository(client).review_buyer(
        "buyer-profile-id",
        "Verified",
        "old rejection reason",
    )

    client.rpc.assert_called_once_with(
        "admin_review_buyer",
        {
            "target_buyer_id": "buyer-profile-id",
            "new_status": "Verified",
            "reason": "",
        },
    )
    client.rpc.return_value.execute.assert_called_once_with()


def test_review_buyer_calls_rpc_with_rejection_reason() -> None:
    client = _client_with_records([])

    SupabaseBuyerRepository(client).review_buyer(
        "buyer-profile-id",
        "Rejected",
        "Business permit is missing.",
    )

    client.rpc.assert_called_once_with(
        "admin_review_buyer",
        {
            "target_buyer_id": "buyer-profile-id",
            "new_status": "Rejected",
            "reason": "Business permit is missing.",
        },
    )


def test_review_buyer_requires_reason_for_rejection() -> None:
    client = _client_with_records([])

    with pytest.raises(ValueError, match="rejection reason"):
        SupabaseBuyerRepository(client).review_buyer(
            "buyer-profile-id",
            "Rejected",
            "  ",
        )

    client.rpc.assert_not_called()


def test_list_offers_maps_current_offer_and_preserves_database_ids() -> None:
    client = _client_with_records([_buyer_record()])

    [offer] = SupabaseBuyerRepository(client).list_offers()

    client.rpc.assert_called_once_with("admin_list_buyers")
    client.rpc.return_value.execute.assert_called_once_with()
    assert offer.offer_id == "offer-id"
    assert offer.buyer_profile_id == "buyer-profile-id"
    assert offer.buyer_identifier is None
    assert offer.buyer_name == "Pili Rice Mill"
    assert offer.business_type == "Rice Mill"
    assert offer.status == "Pending Admin Verification"
    assert offer.buying_price == "₱23.50 / kg"
    assert offer.accepted_quantity == "2,500 kg"
    assert offer.payment_conditions == "Cash upon weighing"
    assert offer.requirements == "Clean and dry palay"
    assert offer.submitted_at == "2026-12-03T10:00:00Z"
    assert offer.last_updated == ""


def test_list_offers_skips_rows_without_offer_id() -> None:
    client = _client_with_records(
        [
            _buyer_record(offer_id=None),
            _buyer_record(offer_id="another-offer-id"),
        ]
    )

    offers = SupabaseBuyerRepository(client).list_offers()

    assert [offer.offer_id for offer in offers] == ["another-offer-id"]


def test_list_offers_preserves_fractional_numeric_quantity() -> None:
    client = _client_with_records(
        [_buyer_record(max_accepted_quantity_kg=2500.5)]
    )

    [offer] = SupabaseBuyerRepository(client).list_offers()

    assert offer.accepted_quantity == "2,500.5 kg"


def test_list_offers_preserves_review_note_and_rejected_status() -> None:
    client = _client_with_records(
        [
            _buyer_record(
                offer_status="Rejected",
                status_note="Missing delivery details.",
            )
        ]
    )

    [offer] = SupabaseBuyerRepository(client).list_offers()

    assert offer.status == "Rejected"
    assert offer.status_note == "Missing delivery details."


@pytest.mark.parametrize("active", [False, True])
def test_set_buyer_active_calls_rpc_with_profile_id_and_boolean(
    active: bool,
) -> None:
    client = _client_with_records([])

    SupabaseBuyerRepository(client).set_buyer_active("buyer-profile-id", active)

    client.rpc.assert_called_once_with(
        "admin_set_buyer_active",
        {
            "target_buyer_id": "buyer-profile-id",
            "new_is_active": active,
        },
    )
    client.rpc.return_value.execute.assert_called_once_with()


def test_set_buyer_active_propagates_rpc_errors() -> None:
    client = _client_with_records([])
    client.rpc.return_value.execute.side_effect = RuntimeError("RPC failed")

    with pytest.raises(RuntimeError, match="RPC failed"):
        SupabaseBuyerRepository(client).set_buyer_active(
            "buyer-profile-id",
            False,
        )


def test_set_buyer_active_requires_profile_id() -> None:
    client = _client_with_records([])

    with pytest.raises(ValueError, match="profile ID"):
        SupabaseBuyerRepository(client).set_buyer_active(None, False)

    client.rpc.assert_not_called()


@pytest.mark.parametrize("status", ["Verified", "Needs Confirmation"])
def test_review_offer_calls_rpc_with_offer_id_and_status(status: str) -> None:
    client = _client_with_records([])

    SupabaseBuyerRepository(client).review_offer("offer-id", status)

    client.rpc.assert_called_once_with(
        "admin_review_offer",
        {
            "target_offer_id": "offer-id",
            "new_status": status,
            "note": None,
        },
    )
    client.rpc.return_value.execute.assert_called_once_with()


def test_review_offer_propagates_rpc_errors() -> None:
    client = _client_with_records([])
    client.rpc.return_value.execute.side_effect = RuntimeError("RPC failed")

    with pytest.raises(RuntimeError, match="RPC failed"):
        SupabaseBuyerRepository(client).review_offer(
            "offer-id",
            "Verified",
        )


def test_review_offer_requires_reason_for_rejection() -> None:
    client = _client_with_records([])

    with pytest.raises(ValueError, match="rejection reason"):
        SupabaseBuyerRepository(client).review_offer(
            "offer-id",
            "Rejected",
            "  ",
        )

    client.rpc.assert_not_called()


def test_review_offer_sends_rejection_reason_to_rpc() -> None:
    client = _client_with_records([])

    SupabaseBuyerRepository(client).review_offer(
        "offer-id",
        "Rejected",
        "Missing delivery details.",
    )

    client.rpc.assert_called_once_with(
        "admin_review_offer",
        {
            "target_offer_id": "offer-id",
            "new_status": "Rejected",
            "note": "Missing delivery details.",
        },
    )


def test_review_offer_rejects_missing_offer_id() -> None:
    client = _client_with_records([])

    with pytest.raises(ValueError, match="offer ID"):
        SupabaseBuyerRepository(client).review_offer(None, "Verified")

    client.rpc.assert_not_called()


def test_list_buyers_maps_buyer_with_offer_and_keeps_ids_separate() -> None:
    client = _client_with_records(
        [_buyer_record(rejection_reason="Business document required")]
    )

    [buyer] = SupabaseBuyerRepository(client).list_buyers()

    assert buyer == AdminBuyer(
        buyer_profile_id="buyer-profile-id",
        account_identifier="auth-user-id",
        business_name="Pili Rice Mill",
        business_type="Rice Mill",
        address="Pili, Camarines Sur",
        contact_number="",
        buyer_verification_status="Pending Verification",
        buyer_verification_reason="Business document required",
        active=True,
        email="pili@example.com",
        offer_price="₱23.50 / kg",
        accepted_quantity="2,500 kg",
        payment_conditions="Cash upon weighing",
        offer_submitted=True,
        offer_status="Pending",
        offer_requirements="Clean and dry palay",
        last_confirmation=None,
    )


def test_list_buyers_marks_buyer_without_offer_and_leaves_offer_fields_unset() -> None:
    client = _client_with_records(
        [
            _buyer_record(
                offer_id=None,
                offer_status=None,
                buying_price_per_kg=None,
                max_accepted_quantity_kg=None,
                payment_method=None,
                requirements=None,
            )
        ]
    )

    [buyer] = SupabaseBuyerRepository(client).list_buyers()

    assert buyer.offer_submitted is False
    assert buyer.offer_status == "No Offer"
    assert buyer.offer_price is None
    assert buyer.accepted_quantity is None
    assert buyer.payment_conditions is None
    assert buyer.offer_requirements is None
    assert buyer.last_confirmation is None


@pytest.mark.parametrize(
    ("source_status", "expected_status"),
    [
        ("Pending Admin Verification", "Pending"),
        ("Verified", "Verified"),
        ("Needs Confirmation", "Needs Confirmation"),
    ],
)
def test_list_buyers_maps_offer_statuses(
    source_status: str, expected_status: str
) -> None:
    client = _client_with_records([_buyer_record(offer_status=source_status)])

    [buyer] = SupabaseBuyerRepository(client).list_buyers()

    assert buyer.offer_status == expected_status


def test_add_buyer_remains_unsupported() -> None:
    repository = SupabaseBuyerRepository(_client_with_records([]))
    buyer = AdminBuyer("Buyer", "Other", True, "No Offer")

    with pytest.raises(NotImplementedError, match="Adding buyers"):
        repository.add_buyer(buyer)


def test_update_buyer_updates_profile_without_plaintext_contact(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import data.admin_portal.buyer_repository as buyer_repository

    monkeypatch.setattr(
        buyer_repository,
        "encryption_service_configured",
        lambda: True,
    )
    monkeypatch.setattr(
        buyer_repository,
        "update_authorized_contact_number",
        lambda *_args: None,
    )
    client = _client_with_records([])
    client.functions.invoke.return_value = {"status": "success"}
    previous = AdminBuyer(
        "Old Rice Mill",
        "Rice Mill",
        True,
        "No Offer",
        address="Old address",
        contact_number="09123456789",
        email="old@example.com",
        buyer_profile_id="buyer-profile-id",
    )
    updated = AdminBuyer(
        "New Rice Mill",
        "Palay Trader",
        True,
        "No Offer",
        address="New address",
        contact_number="09987654321",
        email="new@example.com",
        buyer_profile_id="buyer-profile-id",
    )

    SupabaseBuyerRepository(client).update_buyer(previous, updated)

    client.functions.invoke.assert_called_once_with(
        "admin-update-buyer",
        {
            "body": {
                "buyer_profile_id": "buyer-profile-id",
                "business_name": "New Rice Mill",
                "business_type": "Palay Trader",
                "address": "New address",
                "email": "new@example.com",
            },
            "responseType": "json",
        },
    )


def test_update_buyer_without_encryption_rejects_contact_change(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import data.admin_portal.buyer_repository as buyer_repository

    monkeypatch.setattr(
        buyer_repository,
        "encryption_service_configured",
        lambda: False,
    )
    client = _client_with_records([])
    previous = AdminBuyer(
        "Rice Mill",
        "Rice Mill",
        True,
        "No Offer",
        address="Old address",
        contact_number="",
        email="buyer@example.com",
        buyer_profile_id="buyer-profile-id",
    )
    updated = AdminBuyer(
        "Rice Mill",
        "Rice Mill",
        True,
        "No Offer",
        address="Old address",
        contact_number="09123456789",
        email="buyer@example.com",
        buyer_profile_id="buyer-profile-id",
    )

    with pytest.raises(RuntimeError, match="contact number was not changed"):
        SupabaseBuyerRepository(client).update_buyer(previous, updated)

    client.functions.invoke.assert_not_called()


def test_update_buyer_rejects_invalid_input_without_calling_function() -> None:
    client = _client_with_records([])
    previous = AdminBuyer(
        "Buyer",
        "Other",
        True,
        "No Offer",
        email="buyer@example.com",
        buyer_profile_id="buyer-profile-id",
    )
    updated = AdminBuyer(
        "Buyer",
        "Other",
        True,
        "No Offer",
        email="invalid-email",
        buyer_profile_id="buyer-profile-id",
    )

    with pytest.raises(ValueError, match="valid email"):
        SupabaseBuyerRepository(client).update_buyer(previous, updated)

    client.functions.invoke.assert_not_called()
