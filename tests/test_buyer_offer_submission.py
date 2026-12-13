import asyncio
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1] / "src" / "views" / "farmer_portal"),
)

import flet as ft
import pytest

from views.farmer_portal import offer_preview
from views.buyer_portal import common, dashboard, login, manage_offer


class FakePage:
    def __init__(self) -> None:
        self.width = 1366
        self.height = 900
        self.controls = []
        self.dialogs = []

    def add(self, *controls) -> None:
        self.controls.extend(controls)

    def update(self) -> None:
        pass

    def show_dialog(self, dialog) -> None:
        self.dialogs.append(dialog)


class FakePageLogin:
    """FakePage with dimensions matching the login reference frame (393x852)."""
    def __init__(self) -> None:
        self.width = 393
        self.height = 852
        self.controls = []
        self.dialogs = []

    def add(self, *controls) -> None:
        self.controls.extend(controls)

    def clean(self) -> None:
        self.controls.clear()

    def update(self) -> None:
        pass

    def run_task(self, handler, *args, **kwargs) -> None:
        asyncio.run(handler(*args, **kwargs))

    def show_dialog(self, dialog) -> None:
        self.dialogs.append(dialog)


class FakeSupabase:
    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail
        self.calls = []
        self.permission_calls = []
        self.functions = FakeFunctions(self)

    def rpc(self, name: str, arguments: dict):
        if name == "has_permission":
            self.permission_calls.append((name, arguments))

            class PermissionQuery:
                def execute(inner_self):
                    return SimpleNamespace(data=True)

            return PermissionQuery()
        self.calls.append((name, arguments))

        class FakeQuery:
            def execute(inner_self):
                if self.fail:
                    raise RuntimeError("RPC failed")
                return SimpleNamespace(data="new-offer-uuid")

        return FakeQuery()


class FakeFunctions:
    def __init__(self, supabase) -> None:
        self.supabase = supabase

    def invoke(self, name: str, options: dict):
        body = options["body"]
        self.supabase.calls.append((name, body))
        if self.supabase.fail:
            return {
                "status": "failed",
                "message": "The offer and contact number could not be saved.",
            }
        return {"status": "success", "offer_id": "new-offer-uuid"}


class FakeProfilesQuery:
    """Mock for profiles table query."""
    def __init__(self, profile_data: dict | None) -> None:
        self.profile_data = profile_data
        self.operations = []

    def select(self, columns: str):
        self.operations.append(("select", columns))
        return self

    def eq(self, column: str, value: str):
        self.operations.append(("eq", column, value))
        return self

    def maybe_single(self):
        self.operations.append(("maybe_single",))
        return self

    def execute(self):
        return SimpleNamespace(data=self.profile_data)


class FakeBuyerProfileQuery:
    """Mock for buyer_profiles table query."""
    def __init__(self, profile_data: dict | None) -> None:
        self.profile_data = profile_data
        self.operations = []

    def select(self, columns: str):
        self.operations.append(("select", columns))
        return self

    def eq(self, column: str, value: str):
        self.operations.append(("eq", column, value))
        return self

    def maybe_single(self):
        self.operations.append(("maybe_single",))
        return self

    def execute(self):
        return SimpleNamespace(data=self.profile_data)


class FakeBuyerOfferQuery:
    """Mock for buyer_offers table query."""
    def __init__(
        self,
        offer_data: dict | None,
        error: Exception | None = None,
    ) -> None:
        self.offer_data = offer_data
        self.error = error
        self.operations = []

    def select(self, columns: str):
        self.operations.append(("select", columns))
        return self

    def eq(self, column: str, value: str):
        self.operations.append(("eq", column, value))
        return self

    def is_(self, column: str, value: str):
        self.operations.append(("is", column, value))
        return self

    def maybe_single(self):
        self.operations.append(("maybe_single",))
        return self

    def execute(self):
        if self.error is not None:
            raise self.error
        return SimpleNamespace(data=self.offer_data)


class FakeSupabaseForLogin:
    """Complete fake Supabase for testing main.py buyer login flow."""
    def __init__(
        self,
        *,
        buyer_profile: dict | None = None,
        buyer_offer: dict | None = None,
        buyer_offer_error: Exception | None = None,
        auth_user_id: str = "auth-user-id",
    ) -> None:
        self.buyer_profile = buyer_profile
        self.buyer_offer = buyer_offer
        self.buyer_offer_error = buyer_offer_error
        self.auth_user_id = auth_user_id
        self.auth = SimpleNamespace(
            sign_in_with_password=lambda _credentials: SimpleNamespace(
                user=SimpleNamespace(id=auth_user_id, email="buyer@example.com")
            )
        )
        self.functions = SimpleNamespace(
            invoke=lambda _name, options: {
                "status": {
                    "check": "ready",
                    "clear": "cleared",
                    "failure": "recorded",
                }.get(options["body"].get("action"), "failed")
            },
        )
        self.queries = []
        self.rpc_calls = []

    def rpc(self, name: str, arguments=None):
        self.rpc_calls.append((name, arguments))

        class FakeRpcQuery:
            def execute(inner_self):
                if name == "current_user_access_status":
                    return SimpleNamespace(
                        data=[{"role_key": "buyer", "is_active": True}]
                    )
                if name == "has_permission":
                    return SimpleNamespace(data=True)
                if name == "revoke_current_auth_session":
                    return SimpleNamespace(data=True)
                return SimpleNamespace(data=None)

        return FakeRpcQuery()

    def table(self, name: str):
        if name == "profiles":
            query = FakeProfilesQuery({"role": "buyer"})
            self.queries.append(("profiles", query))
            return query
        if name == "buyer_profiles":
            query = FakeBuyerProfileQuery(self.buyer_profile)
            self.queries.append(("buyer_profiles", query))
            return query
        if name == "buyer_offers":
            query = FakeBuyerOfferQuery(
                self.buyer_offer,
                error=self.buyer_offer_error,
            )
            self.queries.append(("buyer_offers", query))
            return query
        raise AssertionError(f"Unexpected table {name!r}")


def _walk(control: ft.Control):
    yield control
    content = getattr(control, "content", None)
    if content is not None:
        yield from _walk(content)
    for child in getattr(control, "controls", []) or []:
        yield from _walk(child)


def _dialog_text(page: FakePage) -> str:
    dialog = page.dialogs[-1]
    title = getattr(dialog, "title", None)
    title_text = title.value if isinstance(title, ft.Text) else ""
    content_text = " ".join(
        control.value
        for control in _walk(dialog)
        if isinstance(control, ft.Text)
    )
    return f"{title_text} {content_text}".strip()


@pytest.fixture
def offer_flow(monkeypatch):
    import data.supabase_client as supabase_client

    captured = {"offer_forms": [], "dashboards": []}
    monkeypatch.setenv("UMANI_CONTACT_PROTECTION_ENABLED", "true")
    monkeypatch.setenv("SUPABASE_ENVIRONMENT", "staging")
    monkeypatch.setenv("SUPABASE_STAGING_URL", "https://staging.invalid")
    monkeypatch.setenv("SUPABASE_STAGING_PUBLISHABLE_KEY", "publishable-test-key")
    monkeypatch.setattr(supabase_client, "SUPABASE_ENVIRONMENT", "staging")
    monkeypatch.setattr(
        supabase_client,
        "SUPABASE_STAGING_URL",
        "https://staging.invalid",
    )
    monkeypatch.setattr(
        supabase_client,
        "SUPABASE_STAGING_PUBLISHABLE_KEY",
        "publishable-test-key",
    )

    monkeypatch.setattr(
        common,
        "desktop_background",
        lambda _width, _height, _screen: ft.Container(),
    )

    def show_offer_form(_width, _height, buyer, values, **kwargs):
        captured["offer_forms"].append(
            {"buyer": buyer, "values": values, **kwargs}
        )
        return ft.Container()

    def show_dashboard(_width, _height, buyer, **kwargs):
        captured["dashboards"].append(buyer)
        return ft.Container()

    monkeypatch.setattr(manage_offer, "desktop_screen", show_offer_form)
    monkeypatch.setattr(dashboard, "desktop_screen", show_dashboard)
    return captured


def _buyer() -> dashboard.BuyerAccount:
    return dashboard.BuyerAccount(
        business_name="Pili Rice Mill",
        business_type="Rice Mill",
        location="Pili, Camarines Sur",
        verification_status="Verified",
        offer=dashboard.PurchasingOffer(
            buying_price="Not submitted",
            accepted_quantity="Not submitted",
            payment_method="Not submitted",
            requirements="Not submitted",
            status="Not Submitted",
            status_note="",
            last_updated="",
        ),
        email="pili@example.com",
        account_identifier="auth-user-id",
        contact_number="09171234567",
    )


def _buyer_with_offer(offer: dashboard.PurchasingOffer) -> dashboard.BuyerAccount:
    return dashboard.BuyerAccount(
        business_name="Pili Rice Mill",
        business_type="Rice Mill",
        location="Pili, Camarines Sur",
        verification_status="Verified",
        offer=offer,
        email="pili@example.com",
        account_identifier="auth-user-id",
        contact_number="09171234567",
    )


def _feedback(page: FakePage) -> str:
    return page.dialogs[-1].content.value


def _find_sign_in_button(root: ft.Control) -> ft.Control:
    """Find the sign-in button by looking for the positioned wrapper at y=529*scale, then its inner button."""
    # The sign-in button wrapper is positioned at y=529 in reference frame
    # Find the wrapper Container with top around 529*scale
    for control in _walk(root):
        if isinstance(control, ft.Container):
            top = getattr(control, "top", None)
            if top is not None and top > 500:  # Sign-in wrapper at y=529*scale (~555 for scale=1.05)
                # Found the wrapper, now find the inner button with on_click
                for inner in _walk(control):
                    if isinstance(inner, ft.Container) and getattr(inner, "on_click", None) is not None:
                        return inner
    raise AssertionError("Sign-in button not found")


def _fill_login_credentials(root: ft.Control) -> None:
    for control in _walk(root):
        if not isinstance(control, ft.TextField):
            continue
        if control.hint_text == "Email address":
            control.value = "buyer@example.com"
        elif control.hint_text == "Password":
            control.value = "valid-password"
        else:
            continue
        control.on_change(SimpleNamespace(control=control))


# --- Regression tests for main.py buyer login flow ---

def test_buyer_login_profile_query_includes_id_column(monkeypatch) -> None:
    """Test that buyer_profiles SELECT includes 'id' column."""
    import main as shared_main
    import data.supabase_client as supabase_client

    buyer_profile = {
        "id": "buyer-profile-1",
        "user_id": "auth-user-id",
        "business_name": "Pili Rice Mill",
        "business_type": "Rice Mill",
        "address": "Pili, Camarines Sur",
        "contact_number": "09123456789",
        "verification_status": "Verified",
        "rejection_reason": "",
        "is_active": True,
    }
    supabase = FakeSupabaseForLogin(buyer_profile=buyer_profile, buyer_offer=None)
    monkeypatch.setattr(supabase_client, "get_supabase_client", lambda: supabase)

    page = FakePageLogin()
    shared_main.main(page, start_view="login")
    root = page.controls[0]

    # Find and click sign in button
    sign_in_button = _find_sign_in_button(root)
    _fill_login_credentials(root)
    sign_in_button.on_click(None)

    # Verify buyer_profiles query was made with 'id' in SELECT
    buyer_profile_queries = [q for t, q in supabase.queries if t == "buyer_profiles"]
    assert len(buyer_profile_queries) == 1
    query = buyer_profile_queries[0]
    select_ops = [op for op in query.operations if op[0] == "select"]
    assert len(select_ops) == 1
    selected_columns = select_ops[0][1]
    assert "id" in selected_columns, f"SELECT must include 'id', got: {selected_columns}"


def test_buyer_login_offer_query_uses_correct_buyer_profile_id(monkeypatch) -> None:
    """Test that buyer_offers query filters by buyer_profile.id and is_current=true."""
    import main as shared_main
    import data.supabase_client as supabase_client

    buyer_profile = {
        "id": "buyer-profile-1",
        "user_id": "auth-user-id",
        "business_name": "Pili Rice Mill",
        "business_type": "Rice Mill",
        "address": "Pili, Camarines Sur",
        "contact_number": "09123456789",
        "verification_status": "Verified",
        "rejection_reason": "",
        "is_active": True,
    }
    buyer_offer = {
        "id": "offer-1",
        "buyer_id": "buyer-profile-1",
        "buying_price_per_kg": 55.00,
        "max_accepted_quantity_kg": 2050.00,
        "payment_method": "Cash on delivery",
        "requirements": "Clean and dry palay",
        "verification_status": "Verified",
        "updated_at": "Nov 25, 2026",
    }
    supabase = FakeSupabaseForLogin(buyer_profile=buyer_profile, buyer_offer=buyer_offer)
    monkeypatch.setattr(supabase_client, "get_supabase_client", lambda: supabase)

    page = FakePageLogin()
    shared_main.main(page, start_view="login")
    root = page.controls[0]

    sign_in_button = _find_sign_in_button(root)
    _fill_login_credentials(root)
    sign_in_button.on_click(None)

    # Verify buyer_offers query was made with correct filters
    buyer_offer_queries = [q for t, q in supabase.queries if t == "buyer_offers"]
    assert len(buyer_offer_queries) == 1
    query = buyer_offer_queries[0]

    # Check SELECT includes expected columns
    select_ops = [op for op in query.operations if op[0] == "select"]
    assert len(select_ops) == 1
    selected_columns = select_ops[0][1]
    expected_columns = {"id", "buying_price_per_kg", "max_accepted_quantity_kg",
                       "payment_method", "requirements", "verification_status", "updated_at",
                       "status_note"}
    for col in expected_columns:
        assert col in selected_columns, f"SELECT must include '{col}', got: {selected_columns}"

    # Check eq filters
    eq_ops = [op for op in query.operations if op[0] == "eq"]
    eq_filters = {(op[1], op[2]) for op in eq_ops}
    assert ("buyer_id", "buyer-profile-1") in eq_filters, f"Must filter by buyer_id=buyer-profile-1, got: {eq_filters}"
    assert ("is_current", True) in eq_filters, f"Must filter by is_current=true, got: {eq_filters}"

    # Verify no error dialog shown (successful login)
    error_dialogs = [d for d in page.dialogs if "unable" in _dialog_text(page).lower() or "not found" in _dialog_text(page).lower()]
    assert len(error_dialogs) == 0, f"Login should succeed, but got error: {_dialog_text(page)}"


def test_buyer_login_surfaces_offer_load_failure_instead_of_no_offer(
    monkeypatch,
) -> None:
    import main as shared_main
    import data.supabase_client as supabase_client

    buyer_profile = {
        "id": "buyer-profile-1",
        "user_id": "auth-user-id",
        "business_name": "Pili Rice Mill",
        "business_type": "Rice Mill",
        "address": "Pili, Camarines Sur",
        "contact_number": "09123456789",
        "verification_status": "Verified",
        "rejection_reason": "",
        "is_active": True,
    }
    supabase = FakeSupabaseForLogin(
        buyer_profile=buyer_profile,
        buyer_offer_error=RuntimeError("database unavailable"),
    )
    buyer_accounts = []
    monkeypatch.setattr(supabase_client, "get_supabase_client", lambda: supabase)
    monkeypatch.setattr(
        login,
        "main",
        lambda _page, **kwargs: buyer_accounts.append(kwargs["initial_buyer"]),
    )

    page = FakePageLogin()
    shared_main.main(page, start_view="login")
    _fill_login_credentials(page.controls[0])
    _find_sign_in_button(page.controls[0]).on_click(None)

    [buyer] = buyer_accounts
    assert buyer.offer.status == "Status unavailable"
    assert buyer.offer.buying_price == "Unavailable"
    assert "could not be loaded" in buyer.offer.status_note


@pytest.mark.parametrize(
    ("status", "status_note"),
    [
        ("Verified", "Approved and visible to farmers."),
        ("Rejected", "Delivery terms are incomplete."),
    ],
)
def test_buyer_login_loads_persisted_offer_status_and_review_note(
    monkeypatch,
    status: str,
    status_note: str,
) -> None:
    import main as shared_main
    import data.supabase_client as supabase_client

    buyer_profile = {
        "id": "buyer-profile-1",
        "user_id": "auth-user-id",
        "business_name": "Pili Rice Mill",
        "business_type": "Rice Mill",
        "address": "Pili, Camarines Sur",
        "contact_number": "09123456789",
        "verification_status": "Verified",
        "rejection_reason": "",
        "is_active": True,
    }
    buyer_offer = {
        "id": "offer-1",
        "buyer_id": "buyer-profile-1",
        "buying_price_per_kg": 55.0,
        "max_accepted_quantity_kg": 2050,
        "payment_method": "Cash on delivery",
        "requirements": "Clean and dry palay",
        "verification_status": status,
        "updated_at": "2026-12-07T10:00:00Z",
        "status_note": status_note,
    }
    supabase = FakeSupabaseForLogin(
        buyer_profile=buyer_profile,
        buyer_offer=buyer_offer,
    )
    buyer_accounts = []
    monkeypatch.setattr(supabase_client, "get_supabase_client", lambda: supabase)
    monkeypatch.setattr(
        login,
        "main",
        lambda _page, **kwargs: buyer_accounts.append(kwargs["initial_buyer"]),
    )

    page = FakePageLogin()
    shared_main.main(page, start_view="login")
    _fill_login_credentials(page.controls[0])
    _find_sign_in_button(page.controls[0]).on_click(None)

    [buyer] = buyer_accounts
    assert buyer.offer.status == status
    assert buyer.offer.status_note == status_note
    offer_query = next(query for table, query in supabase.queries if table == "buyer_offers")
    assert ("eq", "buyer_id", "buyer-profile-1") in offer_query.operations
    assert ("eq", "is_current", True) in offer_query.operations


def test_buyer_login_with_no_offer_succeeds(monkeypatch) -> None:
    """Test that authenticated Buyer with no offer can still log in."""
    import main as shared_main
    import data.supabase_client as supabase_client

    buyer_profile = {
        "id": "buyer-profile-2",
        "user_id": "auth-user-id",
        "business_name": "New Buyer",
        "business_type": "Trader",
        "address": "Town",
        "contact_number": "09111111111",
        "verification_status": "Verified",
        "rejection_reason": "",
        "is_active": True,
    }
    supabase = FakeSupabaseForLogin(buyer_profile=buyer_profile, buyer_offer=None)
    monkeypatch.setattr(supabase_client, "get_supabase_client", lambda: supabase)

    page = FakePageLogin()
    shared_main.main(page, start_view="login")
    root = page.controls[0]

    sign_in_button = _find_sign_in_button(root)
    _fill_login_credentials(root)
    sign_in_button.on_click(None)

    # Verify buyer_offers query was made but returned None
    buyer_offer_queries = [q for t, q in supabase.queries if t == "buyer_offers"]
    assert len(buyer_offer_queries) == 1

    # Verify no error dialog shown
    error_dialogs = [d for d in page.dialogs if "unable" in _dialog_text(page).lower() or "not found" in _dialog_text(page).lower() or "identify" in _dialog_text(page).lower()]
    assert len(error_dialogs) == 0, f"Login should succeed for buyer with no offer, but got error: {_dialog_text(page)}"


@pytest.mark.parametrize(
    ("initial_status", "expected_permission"),
    [
        ("Not Submitted", "buyer.offer:create_own"),
        ("Verified", "buyer.offer:update_own"),
    ],
)
def test_live_submission_calls_rpc_and_updates_ui_from_successful_request(
    monkeypatch,
    offer_flow,
    initial_status: str,
    expected_permission: str,
) -> None:
    supabase = FakeSupabase()
    preview_writes = []
    monkeypatch.setattr(
        offer_preview,
        "save_offer",
        lambda *args, **kwargs: preview_writes.append((args, kwargs)),
    )
    monkeypatch.setattr(
        offer_preview,
        "get_offer",
        lambda *_args: pytest.fail("Live mode must not read preview offers"),
    )
    page = FakePage()
    initial_buyer = (
        _buyer()
        if initial_status == "Not Submitted"
        else _buyer_with_offer(
            dashboard.PurchasingOffer(
                buying_price="₱55.00 / kg",
                accepted_quantity="Up to 2,050 kg",
                payment_method="Bank transfer",
                requirements="Existing requirements",
                status=initial_status,
                status_note="",
                last_updated="",
            )
        )
    )
    login.main(
        page,
        initial_view="offer",
        initial_buyer=initial_buyer,
        supabase=supabase,
    )
    form = offer_flow["offer_forms"][-1]
    form["values"].update(
        buying_price="23.75",
        accepted_quantity="2,500",
        payment_method="Bank transfer",
        requirements="Clean and dry palay",
    )

    form["on_submit"](None)

    assert supabase.calls == [
        (
            "buyer-contact-protection",
            {
                "action": "submit_offer",
                "new_price": 23.75,
                "new_max_quantity": 2500,
                "new_payment_method": "Bank transfer",
                "new_requirements": "Clean and dry palay",
                "contact_number": "+639171234567",
            },
        )
    ]
    assert supabase.permission_calls == [
        (
            "has_permission",
            {"target_permission_key": expected_permission},
        )
    ]
    assert preview_writes == []
    [updated_buyer] = offer_flow["dashboards"]
    assert updated_buyer.contact_number == "+639171234567"
    assert updated_buyer.offer.buying_price == "₱23.75 / kg"
    assert updated_buyer.offer.accepted_quantity == "Up to 2,500 kg"
    assert updated_buyer.offer.payment_method == "Bank transfer"
    assert updated_buyer.offer.requirements == "Clean and dry palay"
    assert updated_buyer.offer.status == "Pending Admin Verification"
    assert updated_buyer.offer.status_note == ""
    assert updated_buyer.offer.last_updated == ""
    assert "Offer submitted" in _feedback(page)


def test_live_submission_failure_does_not_fall_back_or_show_success(
    monkeypatch, offer_flow
) -> None:
    supabase = FakeSupabase(fail=True)
    preview_writes = []
    monkeypatch.setattr(
        offer_preview,
        "save_offer",
        lambda *args, **kwargs: preview_writes.append((args, kwargs)),
    )
    page = FakePage()
    login.main(
        page,
        initial_view="offer",
        initial_buyer=_buyer(),
        supabase=supabase,
    )
    original_buyer = offer_flow["offer_forms"][-1]["buyer"]

    offer_flow["offer_forms"][-1]["on_submit"](None)

    assert supabase.calls[0][0] == "buyer-contact-protection"
    assert preview_writes == []
    assert offer_flow["dashboards"] == []
    assert offer_flow["offer_forms"][-1]["buyer"] is original_buyer
    assert "could not be saved" in _feedback(page)
    assert "Offer submitted" not in _feedback(page)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("buying_price", "not-a-number"),
        ("buying_price", "inf"),
        ("buying_price", "0"),
        ("accepted_quantity", "1.5"),
        ("accepted_quantity", "0"),
        ("contact_number", ""),
        ("contact_number", "1234"),
    ],
)
def test_invalid_live_submission_inputs_do_not_call_rpc(
    offer_flow, field: str, value: str
) -> None:
    supabase = FakeSupabase()
    page = FakePage()
    login.main(
        page,
        initial_view="offer",
        initial_buyer=_buyer(),
        supabase=supabase,
    )
    offer_flow["offer_forms"][-1]["values"][field] = value

    offer_flow["offer_forms"][-1]["on_submit"](None)

    assert supabase.calls == []
    assert offer_flow["dashboards"] == []
    if field == "contact_number":
        assert "contact number" in _feedback(page).casefold()
    else:
        assert "valid" in _feedback(page).casefold()


def test_preview_submission_still_uses_preview_store(
    monkeypatch, offer_flow
) -> None:
    monkeypatch.setattr(offer_preview, "_OFFERS", {})
    page = FakePage()
    buyer = _buyer()
    login.main(page, initial_view="offer", initial_buyer=buyer)
    form = offer_flow["offer_forms"][-1]
    form["values"].update(
        buying_price="24.00",
        accepted_quantity="1,200",
        payment_method="Cash upon weighing",
        requirements="",
    )

    form["on_submit"](None)

    saved_offer = offer_preview.get_offer("auth-user-id")
    assert saved_offer is not None
    assert saved_offer.buying_price == "24.00"
    assert saved_offer.accepted_quantity == "1200"
    assert saved_offer.payment_method == "Cash upon weighing"
    assert saved_offer.requirements == "No additional requirements"
    assert saved_offer.status == offer_preview.PENDING_ADMIN_VERIFICATION
    [updated_buyer] = offer_flow["dashboards"]
    assert updated_buyer.offer.status == offer_preview.PENDING_ADMIN_VERIFICATION
    assert "Preview offer saved locally" in _feedback(page)
    assert "contact number was not stored" in _feedback(page)


def test_mobile_manage_offer_renders_without_profile_only_contact_option(
    monkeypatch,
) -> None:
    captured = {}

    def show_mobile_offer_form(
        _scale,
        buyer,
        values,
        *,
        on_change,
        on_submit=None,
        on_back=None,
        on_dashboard=None,
        on_offers=None,
        on_profile=None,
        on_settings=None,
    ):
        captured["buyer"] = buyer
        captured["values"] = values
        return ft.Container()

    monkeypatch.setattr(manage_offer, "mobile_screen", show_mobile_offer_form)
    monkeypatch.setattr(
        common,
        "mobile_background",
        lambda _width, _height, _scale, screen: screen,
    )

    login.main(
        FakePageLogin(),
        initial_view="offer",
        initial_buyer=_buyer(),
    )

    assert captured["buyer"].account_identifier == "auth-user-id"
    assert captured["values"]["contact_number"] == "09171234567"


def test_parse_price_display_extracts_raw_value() -> None:
    """Test parsing of formatted price strings."""
    assert login._parse_price_display("₱55.00 / kg") == "55.00"
    assert login._parse_price_display("₱23.50 / kg") == "23.50"
    assert login._parse_price_display("₱100 / kg") == "100"
    assert login._parse_price_display("Not submitted") == "23.50"
    assert login._parse_price_display("") == "23.50"
    assert login._parse_price_display(None) == "23.50"  # type: ignore[arg-type]


def test_parse_quantity_display_extracts_raw_value() -> None:
    """Test parsing of formatted quantity strings."""
    assert login._parse_quantity_display("Up to 2,050 kg") == "2050"
    assert login._parse_quantity_display("Up to 1,500 kg") == "1500"
    assert login._parse_quantity_display("Up to 3000 kg") == "3000"
    assert login._parse_quantity_display("Not submitted") == "2000"
    assert login._parse_quantity_display("") == "2000"
    assert login._parse_quantity_display(None) == "2000"  # type: ignore[arg-type]


def test_login_uses_buyer_offer_for_form_initialization_when_supabase_provided(
    monkeypatch, offer_flow
) -> None:
    """Test that login.main uses the buyer's offer for form values when supabase is provided."""
    # Create a buyer with a verified offer
    offer = dashboard.PurchasingOffer(
        buying_price="₱55.00 / kg",
        accepted_quantity="Up to 2,050 kg",
        payment_method="Cash on delivery",
        requirements="Clean and dry palay",
        status="Verified",
        status_note="Approved and visible to farmers.",
        last_updated="Nov 25, 2026",
    )
    buyer = _buyer_with_offer(offer)
    
    supabase = FakeSupabase()
    monkeypatch.setattr(
        offer_preview,
        "get_offer",
        lambda *_args: pytest.fail("Live mode must not read preview offers"),
    )
    page = FakePage()
    login.main(
        page,
        initial_view="offer",
        initial_buyer=buyer,
        supabase=supabase,
    )
    form = offer_flow["offer_forms"][-1]
    # Form values should be initialized from the buyer's offer (parsed raw values)
    assert form["values"]["buying_price"] == "55.00"
    assert form["values"]["accepted_quantity"] == "2050"
    assert form["values"]["payment_method"] == "Cash on delivery"
    assert form["values"]["requirements"] == "Clean and dry palay"


def test_login_uses_buyer_offer_for_pending_status(
    monkeypatch, offer_flow
) -> None:
    """Test that login.main correctly handles pending offer status."""
    offer = dashboard.PurchasingOffer(
        buying_price="₱45.50 / kg",
        accepted_quantity="Up to 1,500 kg",
        payment_method="Bank transfer",
        requirements="Dry palay only",
        status="Pending Admin Verification",
        status_note="Awaiting admin verification.",
        last_updated="Nov 20, 2026",
    )
    buyer = _buyer_with_offer(offer)
    
    supabase = FakeSupabase()
    monkeypatch.setattr(
        offer_preview,
        "get_offer",
        lambda *_args: pytest.fail("Live mode must not read preview offers"),
    )
    page = FakePage()
    login.main(
        page,
        initial_view="offer",
        initial_buyer=buyer,
        supabase=supabase,
    )
    form = offer_flow["offer_forms"][-1]
    assert form["values"]["buying_price"] == "45.50"
    assert form["values"]["accepted_quantity"] == "1500"
    assert form["values"]["payment_method"] == "Bank transfer"
    assert form["values"]["requirements"] == "Dry palay only"


def test_login_handles_not_submitted_offer(
    monkeypatch, offer_flow
) -> None:
    """Test that login.main handles 'Not Submitted' offer correctly."""
    offer = dashboard.PurchasingOffer(
        buying_price="Not submitted",
        accepted_quantity="Not submitted",
        payment_method="Not submitted",
        requirements="Not submitted",
        status="Not Submitted",
        status_note="",
        last_updated="",
    )
    buyer = _buyer_with_offer(offer)
    
    supabase = FakeSupabase()
    monkeypatch.setattr(
        offer_preview,
        "get_offer",
        lambda *_args: pytest.fail("Live mode must not read preview offers"),
    )
    page = FakePage()
    login.main(
        page,
        initial_view="offer",
        initial_buyer=buyer,
        supabase=supabase,
    )
    form = offer_flow["offer_forms"][-1]
    # Should fall back to defaults when offer is "Not Submitted"
    assert form["values"]["buying_price"] == "23.50"
    assert form["values"]["accepted_quantity"] == "2000"
    assert form["values"]["payment_method"] == manage_offer.PAYMENT_METHODS[0]
    assert form["values"]["requirements"] == "No additional requirements"


def test_login_preview_mode_still_uses_preview_store(
    monkeypatch, offer_flow
) -> None:
    """Test that preview mode (supabase=None) still uses offer_preview."""
    monkeypatch.setattr(offer_preview, "_OFFERS", {})
    page = FakePage()
    buyer = _buyer()
    # No supabase = preview mode
    login.main(page, initial_view="offer", initial_buyer=buyer)
    form = offer_flow["offer_forms"][-1]
    form["values"].update(
        buying_price="24.00",
        accepted_quantity="1,200",
        payment_method="Cash upon weighing",
        requirements="",
    )

    form["on_submit"](None)

    saved_offer = offer_preview.get_offer("auth-user-id")
    assert saved_offer is not None
    assert saved_offer.buying_price == "24.00"
    assert saved_offer.accepted_quantity == "1200"
    assert saved_offer.payment_method == "Cash upon weighing"
    assert saved_offer.requirements == "No additional requirements"
    assert saved_offer.status == offer_preview.PENDING_ADMIN_VERIFICATION
    [updated_buyer] = offer_flow["dashboards"]
    assert updated_buyer.offer.status == offer_preview.PENDING_ADMIN_VERIFICATION
    assert "Preview offer saved locally" in _feedback(page)
    assert "contact number was not stored" in _feedback(page)
