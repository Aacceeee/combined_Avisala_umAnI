import asyncio
import logging
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1] / "src" / "views" / "farmer_portal"),
)

import flet as ft
import pytest
from supabase_functions.errors import FunctionsHttpError

from views.farmer_portal import account_preview, offer_preview
from data.admin_portal import data
from views.admin_portal import (
    buyer_details,
    buyers,
    common,
    dashboard,
    edit_buyer as edit_buyer_screen,
    login,
    offer_management,
    offer_verification,
    pending_offer_submissions,
    user_management,
)
from security.admin_portal import reauthentication
from views.admin_portal.buyer_details import _has_submitted_offer
from data.admin_portal.buyer_repository import SupabaseBuyerRepository
from data.admin_portal.data import AdminBuyer


class FakePage:
    def __init__(self) -> None:
        self.width = 1366
        self.height = 900
        self.dialogs = []
        self.updates = 0
        self.tasks = []
        self.controls = []

    def add(self, *controls) -> None:
        self.controls.extend(controls)

    def update(self) -> None:
        self.updates += 1

    def show_dialog(self, dialog) -> None:
        self.dialogs.append(dialog)

    def pop_dialog(self) -> None:
        self.dialogs.pop()

    def run_task(self, handler, *args, **kwargs) -> None:
        self.tasks.append(handler(*args, **kwargs))

    def run_pending_tasks(self) -> None:
        while self.tasks:
            asyncio.run(self.tasks.pop(0))


class FakeRpcQuery:
    def __init__(self, database, name: str, params: dict | None) -> None:
        self.database = database
        self.name = name
        self.params = params

    def execute(self):
        if self.name == "admin_list_buyers":
            self.database.list_calls += 1
            return SimpleNamespace(data=[dict(self.database.record)])
        if self.name == "admin_review_buyer":
            if self.database.fail_review:
                raise RuntimeError("RPC rejected the request")
            self.database.record["verification_status"] = self.params["new_status"]
            self.database.record["rejection_reason"] = self.params["reason"]
            return SimpleNamespace(data=None)
        if self.name == "admin_set_buyer_active":
            if self.database.fail_activation:
                raise RuntimeError("RPC rejected the request")
            self.database.record["is_active"] = self.params["new_is_active"]
            return SimpleNamespace(data=None)
        if self.name == "admin_review_offer":
            if self.database.fail_offer_review:
                raise RuntimeError("RPC rejected the request")
            self.database.record["offer_status"] = self.params["new_status"]
            self.database.record["status_note"] = self.params["note"]
            return SimpleNamespace(data=None)
        raise AssertionError(f"Unexpected RPC: {self.name}")


class FakeSupabase:
    def __init__(
        self,
        record: dict,
        *,
        fail_review: bool = False,
        fail_activation: bool = False,
        fail_offer_review: bool = False,
    ) -> None:
        self.record = record
        self.fail_review = fail_review
        self.fail_activation = fail_activation
        self.fail_offer_review = fail_offer_review
        self.list_calls = 0
        self.calls = []
        self.auth = SimpleNamespace(
            get_session=lambda: SimpleNamespace(
                access_token="staging-admin-access-token"
            )
        )

    def rpc(self, name: str, params: dict | None = None) -> FakeRpcQuery:
        self.calls.append((name, params))
        return FakeRpcQuery(self, name, params)


@pytest.fixture
def captured_screens(monkeypatch):
    captured = {
        "buyer_lists": [],
        "buyer_details": [],
        "edit_buyer": [],
        "offer_actions": [],
        "managed_offers": [],
        "pending_offers": [],
        "buyer_list_args": [],
        "dashboard_args": [],
    }
    monkeypatch.setattr(
        reauthentication,
        "require_recent_authentication",
        lambda _page, _supabase, on_verified, _on_failure, **_kwargs: on_verified(),
    )

    monkeypatch.setattr(
        common,
        "desktop_background",
        lambda _width, _height, _screen: ft.Container(),
    )

    def show_buyers(_width, _height, visible_buyers, **kwargs):
        captured["buyer_list_args"].append(kwargs)
        captured["buyer_lists"].append(
            (list(visible_buyers), kwargs["total_count"])
        )
        return ft.Container()

    def show_dashboard(*_args, **kwargs):
        captured["dashboard_args"].append(kwargs)
        return ft.Container()

    def show_buyer_details(_width, _height, buyer, **kwargs):
        captured["buyer_details"].append({"buyer": buyer, **kwargs})
        return ft.Container()

    def show_edit_buyer(_width, _height, buyer, state, **kwargs):
        captured["edit_buyer"].append(
            {"buyer": buyer, "state": state, **kwargs}
        )
        return ft.Container()

    def show_offer_actions(*_args, **kwargs):
        captured["offer_actions"].append(
            {"offers": list(_args[2]), **kwargs}
        )
        return ft.Container()

    def show_managed_offers(_width, _height, offers, **kwargs):
        captured["managed_offers"].append((list(offers), kwargs))
        return ft.Container()

    def show_pending_offers(_width, _height, offers, **kwargs):
        captured["pending_offers"].append((list(offers), kwargs))
        return ft.Container()

    monkeypatch.setattr(buyers, "desktop_screen", show_buyers)
    monkeypatch.setattr(dashboard, "desktop_screen", show_dashboard)
    monkeypatch.setattr(buyer_details, "desktop_screen", show_buyer_details)
    monkeypatch.setattr(edit_buyer_screen, "desktop_screen", show_edit_buyer)
    monkeypatch.setattr(offer_verification, "desktop_screen", show_offer_actions)
    monkeypatch.setattr(offer_management, "desktop_screen", show_managed_offers)
    monkeypatch.setattr(
        pending_offer_submissions,
        "desktop_screen",
        show_pending_offers,
    )
    return captured


def test_live_buyer_load_failure_is_logged(
    caplog: pytest.LogCaptureFixture,
) -> None:
    class FailingRepository(SupabaseBuyerRepository):
        def list_buyers(self):
            raise RuntimeError("private database detail")

    page = FakePage()
    with caplog.at_level(logging.ERROR, logger="views.admin_portal.login"):
        login.main(
            page,
            initial_view="dashboard",
            repository=FailingRepository(FakeSupabase(_rpc_record())),
        )

    assert "Could not load Admin buyer records." in caplog.text
    assert "private database detail" in caplog.text


def test_retry_buyer_load_failure_logs_and_shows_safe_feedback(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    class FailingRepository(SupabaseBuyerRepository):
        def list_buyers(self):
            raise RuntimeError("private database detail")

    messages = []
    monkeypatch.setattr(
        common,
        "show_feedback",
        lambda _page, message: messages.append(message),
    )
    page = FakePage()
    with caplog.at_level(logging.ERROR, logger="views.admin_portal.login"):
        login.main(
            page,
            initial_view="dashboard",
            repository=FailingRepository(FakeSupabase(_rpc_record())),
        )

        root = page.controls[0]
        retry_button = next(
            control
            for control in _walk_controls(root)
            if isinstance(control, ft.Button) and control.on_click is not None
        )
        retry_button.on_click(None)

    assert "Could not refresh Admin buyer records." in caplog.text
    assert messages[-1] == "Buyer records could not be loaded. Please try again."
    assert "private database detail" not in messages[-1]


def test_dashboard_view_all_opens_complete_buyer_and_offer_lists(
    monkeypatch, captured_screens
) -> None:
    database = FakeSupabase(
        _rpc_record(
            offer_id="current-offer-id",
            offer_status="Pending Admin Verification",
            buying_price_per_kg=23.5,
            max_accepted_quantity_kg=2500,
            payment_method="Cash upon weighing",
            requirements="Clean and dry palay",
            submitted_at="2026-12-03T10:00:00Z",
        )
    )
    page = FakePage()
    login.main(
        page,
        initial_view="dashboard",
        repository=SupabaseBuyerRepository(database),
    )
    dashboard_actions = captured_screens["dashboard_args"][-1]
    assert dashboard_actions["active_offer_count"] == 0

    dashboard_actions["on_view_all_buyers"](None)
    buyer_actions = captured_screens["buyer_list_args"][-1]
    rendered_buyer_screens = len(captured_screens["buyer_lists"])
    buyer_actions["on_search"](
        SimpleNamespace(control=SimpleNamespace(value="no matching buyer"))
    )
    assert len(captured_screens["buyer_lists"]) == rendered_buyer_screens
    captured_screens["buyer_list_args"][-1]["on_view_all"](None)

    assert captured_screens["buyer_lists"][-1][0][0].business_name == (
        "Pili Rice Mill"
    )
    assert captured_screens["buyer_list_args"][-1]["query"] == ""

    dashboard_actions["on_view_all_offers"](None)
    page.run_pending_tasks()
    [offer] = captured_screens["managed_offers"][-1][0]
    assert offer.offer_id == "current-offer-id"
    offer_actions = captured_screens["managed_offers"][-1][1]
    offer_actions["on_status_change"]("Rejected")
    assert captured_screens["managed_offers"][-1][1]["status"] == "Rejected"
    captured_screens["managed_offers"][-1][1]["on_view_all"](None)

    filters = captured_screens["managed_offers"][-1][1]
    assert filters["status"] == "All"
    assert filters["query"] == ""
    assert filters["business_type"] == "All Types"
    [offer] = captured_screens["managed_offers"][-1][0]
    assert offer.offer_id == "current-offer-id"


def test_live_dashboard_counts_only_active_verified_offers(
    monkeypatch, captured_screens
) -> None:
    database = FakeSupabase(
        _rpc_record(
            offer_id="current-offer-id",
            offer_status="Verified",
            buying_price_per_kg=23.5,
            max_accepted_quantity_kg=2500,
            payment_method="Cash upon weighing",
            requirements="Clean and dry palay",
            verification_status="Verified",
        )
    )

    login.main(
        FakePage(),
        initial_view="dashboard",
        repository=SupabaseBuyerRepository(database),
    )

    assert captured_screens["dashboard_args"][-1]["active_offer_count"] == 1


def _rpc_record(**overrides) -> dict:
    record = {
        "buyer_profile_id": "buyer-profile-id",
        "user_id": "auth-user-id",
        "business_name": "Pili Rice Mill",
        "business_type": "Rice Mill",
        "address": "Pili, Camarines Sur",
        "contact_number": "09123456789",
        "verification_status": "Pending Verification",
        "rejection_reason": "Old reason",
        "is_active": True,
        "email": "pili@example.com",
        "offer_id": None,
        "offer_status": None,
        "buying_price_per_kg": None,
        "max_accepted_quantity_kg": None,
        "payment_method": None,
        "requirements": None,
        "submitted_at": None,
        "status_note": None,
    }
    record.update(overrides)
    return record


def _feedback_text(page: FakePage) -> str:
    return page.dialogs[-1].content.value


def _walk_controls(control):
    yield control
    content = getattr(control, "content", None)
    if content is not None:
        yield from _walk_controls(content)
    for child in getattr(control, "controls", None) or []:
        yield from _walk_controls(child)
    for row in getattr(control, "rows", None) or []:
        for cell in row.cells:
            cell_content = getattr(cell, "content", None)
            if cell_content is not None:
                yield from _walk_controls(cell_content)


@pytest.mark.parametrize("layout", ["mobile", "desktop"])
def test_dashboard_view_all_controls_are_clickable(layout: str) -> None:
    called = []

    def on_view_all_buyers(_event) -> None:
        called.append("buyers")

    def on_view_all_offers(_event) -> None:
        called.append("offers")

    if layout == "mobile":
        screen = dashboard.mobile_screen(
            1,
            pending_count=0,
            active_offer_count=0,
            activities=[],
            on_view_all_buyers=on_view_all_buyers,
            on_view_all_offers=on_view_all_offers,
        )
    else:
        screen = dashboard.desktop_screen(
            1366,
            900,
            pending_count=0,
            active_offer_count=0,
            activities=[],
            on_view_all_buyers=on_view_all_buyers,
            on_view_all_offers=on_view_all_offers,
        )

    links = [
        control
        for control in _walk_controls(screen)
        if isinstance(control, ft.Container)
        and control.on_click in {on_view_all_buyers, on_view_all_offers}
    ]
    assert len(links) == 2
    for link in links:
        link.on_click(None)

    assert sorted(called) == ["buyers", "offers"]


def test_active_verified_offer_count_uses_live_buyer_offer_state() -> None:
    buyers = [
        AdminBuyer(
            "Active verified buyer",
            "Rice Mill",
            True,
            "Verified",
            offer_submitted=True,
            buyer_verification_status="Verified",
        ),
        AdminBuyer(
            "Pending offer",
            "Rice Mill",
            True,
            "Pending",
            offer_submitted=True,
            buyer_verification_status="Verified",
        ),
        AdminBuyer(
            "Inactive buyer",
            "Rice Mill",
            False,
            "Verified",
            offer_submitted=True,
            buyer_verification_status="Verified",
        ),
        AdminBuyer(
            "Unverified buyer",
            "Rice Mill",
            True,
            "Verified",
            offer_submitted=True,
            buyer_verification_status="Pending",
        ),
    ]

    assert data.count_active_verified_offers(buyers) == 1


@pytest.mark.parametrize("layout", ["mobile", "desktop"])
def test_live_admin_dashboard_exposes_user_management_action(layout: str) -> None:
    called = []

    def on_manage_users(_event) -> None:
        called.append("manage_users")

    if layout == "mobile":
        screen = dashboard.mobile_screen(
            1,
            on_manage_users=on_manage_users,
            show_manage_users=True,
        )
    else:
        screen = dashboard.desktop_screen(
            1366,
            900,
            on_manage_users=on_manage_users,
            show_manage_users=True,
        )

    actions = [
        control
        for control in _walk_controls(screen)
        if isinstance(control, ft.Container)
        and control.on_click is on_manage_users
    ]
    assert len(actions) == 1
    actions[0].on_click(None)
    assert called == ["manage_users"]


def test_desktop_dashboard_places_quick_action_buttons_side_by_side() -> None:
    def on_review(_event) -> None:
        pass

    def on_manage_users(_event) -> None:
        pass

    screen = dashboard.desktop_screen(
        1366,
        900,
        on_review_offers=on_review,
        on_manage_users=on_manage_users,
        show_manage_users=True,
    )

    action_row = next(
        control
        for control in _walk_controls(screen)
        if isinstance(control, ft.Row)
        and {child.on_click for child in control.controls if isinstance(child, ft.Container)}
        == {on_review, on_manage_users}
    )
    assert len(action_row.controls) == 2


def test_user_management_screen_displays_authorized_account_records() -> None:
    screen = user_management.screen(
        1366,
        900,
        users=[
            {
                "user_id": "user-1",
                "email": "admin@example.com",
                "username": "admin",
                "full_name": "Admin User",
                "is_active": True,
                "role_keys": ["admin"],
                "verification_status": None,
            }
        ],
    )

    assert isinstance(screen, ft.Container)
    assert any(isinstance(control, ft.DataTable) for control in _walk_controls(screen))
    assert any(
        isinstance(control, ft.Text) and control.value == "Not applicable"
        for control in _walk_controls(screen)
    )


def test_desktop_user_management_panels_stretch_to_equal_width() -> None:
    screen = user_management.screen(1366, 900, users=[])

    content = screen.content.content
    assert isinstance(content, ft.Column)
    assert content.horizontal_alignment == ft.CrossAxisAlignment.STRETCH


def test_user_management_mobile_displays_accounts_as_verification_cards() -> None:
    screen = user_management.screen(
        390,
        844,
        users=[
            {
                "user_id": "buyer-1",
                "email": "buyer@example.com",
                "username": "buyer",
                "full_name": "Buyer User",
                "is_active": False,
                "role_keys": ["buyer"],
                "verification_status": "Pending Verification",
            }
        ],
    )
    controls = list(_walk_controls(screen))
    texts = [
        control.value for control in controls if isinstance(control, ft.Text)
    ]

    assert not any(isinstance(control, ft.DataTable) for control in controls)
    assert "Role: Buyer" in texts
    assert "Account: Inactive" in texts
    assert "Buyer verification: Pending Verification" in texts


@pytest.mark.parametrize("layout", ["mobile", "desktop"])
def test_user_management_invitation_fields_follow_selected_role(layout: str) -> None:
    invited = []
    page = FakePage()
    width = 390 if layout == "mobile" else 1366
    screen = user_management.screen(
        width,
        900,
        users=[],
        page=page,
        on_create=invited.append,
    )

    controls = list(_walk_controls(screen))
    role = next(
        control
        for control in controls
        if isinstance(control, ft.Dropdown) and control.label == "Role"
    )

    def visible_labels() -> set[str]:
        return {
            control.label
            for control in _walk_controls(screen)
            if isinstance(control, ft.TextField)
        }

    assert visible_labels() == {
        "Email",
        "Username",
        "Full Name",
        "Phone Number (optional)",
        "Location (optional)",
    }

    role.value = "buyer"
    role.on_select(None)
    assert visible_labels() == {
        "Email",
        "Username",
        "Full Name",
        "Business Name",
        "Business Address",
    }
    buyer_fields = {
        control.label: control
        for control in _walk_controls(screen)
        if isinstance(control, ft.TextField)
    }
    buyer_fields["Business Name"].value = "Temporary value"
    buyer_type = next(
        control
        for control in _walk_controls(screen)
        if isinstance(control, ft.Dropdown) and control.label == "Business Type"
    )
    assert buyer_type in _walk_controls(screen)

    role.value = "auditor"
    role.on_select(None)
    assert visible_labels() == {"Email", "Username", "Full Name"}
    assert buyer_fields["Business Name"].value == ""
    assert buyer_type not in _walk_controls(screen)

    role.value = "admin"
    role.on_select(None)
    assert visible_labels() == {"Email", "Username", "Full Name"}
    assert buyer_fields["Business Name"].value == ""

    fields = {
        control.label: control
        for control in _walk_controls(screen)
        if isinstance(control, ft.TextField)
    }
    fields["Email"].value = "new-admin@example.com"
    fields["Username"].value = "new_admin"
    fields["Full Name"].value = "New Admin"
    next(
        control
        for control in _walk_controls(screen)
        if isinstance(control, ft.Button) and control.content == "Send invitation"
    ).on_click(None)

    assert invited == []
    assert len(page.dialogs) == 1
    confirm = next(
        action
        for action in page.dialogs[0].actions
        if isinstance(action, ft.Button) and action.content == "Confirm"
    )
    confirm.on_click(None)
    assert invited == [
        {
            "email": "new-admin@example.com",
            "username": "new_admin",
            "full_name": "New Admin",
            "role": "admin",
        }
    ]


def test_user_management_submits_only_buyer_profile_fields() -> None:
    invited = []
    screen = user_management.screen(
        1366,
        900,
        users=[],
        on_create=invited.append,
    )
    controls = list(_walk_controls(screen))
    role = next(
        control
        for control in controls
        if isinstance(control, ft.Dropdown) and control.label == "Role"
    )
    role.value = "buyer"
    role.on_select(None)

    fields = {
        control.label: control
        for control in _walk_controls(screen)
        if isinstance(control, ft.TextField)
    }
    for label, value in {
        "Email": "buyer@example.com",
        "Username": "pili_buyer",
        "Full Name": "Pat Buyer",
        "Business Name": "Pili Rice Mill",
        "Business Address": "123 Main Street, Pili",
    }.items():
        fields[label].value = value
    next(
        control
        for control in _walk_controls(screen)
        if isinstance(control, ft.Dropdown) and control.label == "Business Type"
    ).value = "Rice Mill"
    next(
        control
        for control in _walk_controls(screen)
        if isinstance(control, ft.Button) and control.content == "Send invitation"
    ).on_click(None)

    assert invited == [
        {
            "email": "buyer@example.com",
            "username": "pili_buyer",
            "full_name": "Pat Buyer",
            "role": "buyer",
            "business_name": "Pili Rice Mill",
            "business_type": "Rice Mill",
            "address": "123 Main Street, Pili",
        }
    ]


def test_user_management_password_reset_action_targets_the_selected_account() -> None:
    reset_users = []
    screen = user_management.screen(
        1366,
        900,
        users=[
            {
                "user_id": "user-1",
                "email": "farmer@example.com",
                "username": "farmer",
                "full_name": "Farmer User",
                "is_active": True,
                "role_keys": ["farmer"],
            }
        ],
        on_reset_password=reset_users.append,
    )

    reset_button = next(
        control
        for control in _walk_controls(screen)
        if isinstance(control, ft.TextButton)
        and control.content == "Send password reset"
    )
    assert not reset_button.disabled

    reset_button.on_click(None)

    assert reset_users == ["user-1"]


def test_user_management_disables_password_reset_without_email_address() -> None:
    screen = user_management.screen(
        1366,
        900,
        users=[{"user_id": "user-1", "role_keys": ["farmer"], "is_active": True}],
        on_reset_password=lambda _user_id: None,
    )

    reset_button = next(
        control
        for control in _walk_controls(screen)
        if isinstance(control, ft.TextButton)
        and control.content == "Send password reset"
    )

    assert reset_button.disabled


def test_user_management_wires_creation_activation_and_role_callbacks() -> None:
    created_accounts = []
    active_changes = []
    assigned_roles = []
    revoked_roles = []
    screen = user_management.screen(
        1366,
        900,
        users=[
            {
                "user_id": "admin-2",
                "email": "second-admin@example.com",
                "username": "second_admin",
                "full_name": "Second Admin",
                "is_active": True,
                "role_keys": ["admin"],
            }
        ],
        on_create=created_accounts.append,
        on_set_active=lambda user_id, active: active_changes.append(
            (user_id, active)
        ),
        on_assign_role=lambda user_id, role: assigned_roles.append(
            (user_id, role)
        ),
        on_revoke_role=lambda user_id, role: revoked_roles.append(
            (user_id, role)
        ),
        on_reset_password=lambda _user_id: None,
    )
    controls = list(_walk_controls(screen))
    for control in controls:
        if isinstance(control, ft.TextField):
            control.value = {
                "Email": "new-farmer@example.com",
                "Username": "new_farmer",
                "Full Name": "New Farmer",
            }.get(control.label, "")

    next(
        control
        for control in controls
        if isinstance(control, ft.Button)
        and control.content == "Send invitation"
    ).on_click(None)
    role_selector = next(
        control
        for control in controls
        if isinstance(control, ft.Dropdown)
        and control.label == "Role to modify"
    )
    role_selector.value = "auditor"
    next(
        control
        for control in controls
        if isinstance(control, ft.TextButton)
        and control.content == "Assign role"
    ).on_click(None)
    next(
        control
        for control in controls
        if isinstance(control, ft.TextButton)
        and control.content == "Revoke role"
    ).on_click(None)
    next(
        control
        for control in controls
        if isinstance(control, ft.TextButton)
        and control.content == "Deactivate"
    ).on_click(None)

    assert created_accounts[0]["email"] == "new-farmer@example.com"
    assert created_accounts[0]["role"] == "farmer"
    assert assigned_roles == [("admin-2", "auditor")]
    assert revoked_roles == [("admin-2", "auditor")]
    assert active_changes == [("admin-2", False)]


def test_user_management_approves_only_pending_auditor_requests() -> None:
    approvals = []
    screen = user_management.screen(
        1366,
        900,
        users=[
            {
                "user_id": "pending-user",
                "email": "auditor@example.com",
                "username": "auditor",
                "full_name": "Auditor Applicant",
                "is_active": False,
                "role_keys": ["auditor_pending"],
            }
        ],
        on_approve_auditor=approvals.append,
    )
    controls = list(_walk_controls(screen))

    next(
        control
        for control in controls
        if isinstance(control, ft.TextButton)
        and control.content == "Approve Auditor"
    ).on_click(None)

    texts = [
        control.value for control in controls if isinstance(control, ft.Text)
    ]
    assert approvals == ["pending-user"]
    assert "Auditor (pending approval)" in texts
    assert "Awaiting Admin approval" in texts


def test_user_management_does_not_render_empty_list_after_load_failure() -> None:
    screen = user_management.screen(
        1366,
        900,
        users=[],
        error="The account-list database function failed.",
    )
    texts = [
        control.value
        for control in _walk_controls(screen)
        if isinstance(control, ft.Text)
    ]

    assert "The account-list database function failed." in texts
    assert not any("No account records were returned." == text for text in texts)
    assert any("unavailable until the load error" in text for text in texts)


def test_user_management_confirms_sensitive_account_actions() -> None:
    page = FakePage()
    changes = []
    screen = user_management.screen(
        1366,
        900,
        page=page,
        users=[
            {
                "user_id": "user-1",
                "email": "farmer@example.com",
                "username": "farmer",
                "full_name": "Farmer User",
                "is_active": True,
                "role_keys": ["farmer"],
            }
        ],
        on_set_active=lambda user_id, active: changes.append((user_id, active)),
    )
    deactivate = next(
        control
        for control in _walk_controls(screen)
        if isinstance(control, ft.TextButton) and control.content == "Deactivate"
    )

    deactivate.on_click(None)

    assert changes == []
    assert len(page.dialogs) == 1
    page.dialogs[0].actions[1].on_click(None)
    assert changes == [("user-1", False)]


@pytest.mark.parametrize("layout", ["mobile", "desktop"])
def test_buyer_view_all_button_is_clickable(layout: str) -> None:
    called = []

    def on_view_all(_event) -> None:
        called.append(True)

    buyer = AdminBuyer("Pili Rice Mill", "Rice Mill", True, "Pending")
    if layout == "mobile":
        screen = buyers.mobile_screen(
            1,
            [buyer],
            total_count=1,
            on_view_all=on_view_all,
        )
    else:
        screen = buyers.desktop_screen(
            1366,
            900,
            [buyer],
            total_count=1,
            on_view_all=on_view_all,
        )

    view_all = next(
        control
        for control in _walk_controls(screen)
        if isinstance(control, ft.Container)
        and control.on_click is on_view_all
    )
    view_all.on_click(None)

    assert called == [True]


def test_supplied_repository_is_used_without_sample_buyers(
    monkeypatch, captured_screens
) -> None:
    buyer = AdminBuyer(
        "Live Rice Mill",
        "Rice Mill",
        True,
        "No Offer",
        account_identifier="auth-user-id",
        buyer_profile_id="buyer-profile-id",
    )

    class RecordingRepository:
        calls = 0

        def list_buyers(self):
            self.calls += 1
            return [buyer]

        def add_buyer(self, _buyer):
            raise AssertionError("Unexpected add")

        def update_buyer(self, _previous, _updated):
            raise AssertionError("Unexpected update")

    repository = RecordingRepository()
    page = FakePage()
    preview_buyer = AdminBuyer(
        "Preview Buyer",
        "Other",
        True,
        "No Offer",
        email="preview@example.com",
    )
    login.main(
        page,
        initial_view="buyers",
        additional_buyers=[preview_buyer],
        repository=repository,
    )

    assert repository.calls == 1
    assert captured_screens["buyer_lists"] == [([buyer], 1)]


def test_live_offer_without_timestamp_is_still_displayable() -> None:
    buyer = AdminBuyer(
        "Live Rice Mill",
        "Rice Mill",
        True,
        "Pending",
        offer_price="₱23.50 / kg",
        accepted_quantity="2,500 kg",
        payment_conditions="Cash upon weighing",
        offer_submitted=True,
        last_confirmation=None,
    )
    no_offer_buyer = AdminBuyer("No Offer Buyer", "Other", True, "No Offer")
    incomplete_offer = AdminBuyer(
        "Incomplete Offer Buyer",
        "Other",
        True,
        "Pending",
        offer_submitted=True,
    )

    assert _has_submitted_offer(buyer) is True
    assert _has_submitted_offer(incomplete_offer) is True
    assert _has_submitted_offer(no_offer_buyer) is False
    assert buyers._status_style(no_offer_buyer)[-1] == "No Offer"


def _control_texts(control) -> set[str]:
    return {
        child.value
        for child in _walk_controls(control)
        if isinstance(child, ft.Text) and isinstance(child.value, str)
    }


def test_buyer_details_exposes_retry_geocoding_for_unresolved_location() -> None:
    buyer = AdminBuyer(
        "Location Pending Buyer",
        "Rice Mill",
        True,
        "Verified",
        buyer_profile_id="buyer-profile-id",
        geocoding_status="needs_review",
    )
    retry_calls = []
    screen = buyer_details.desktop_screen(
        1366,
        900,
        buyer,
        on_retry_geocoding=retry_calls.append,
    )
    retry_button = next(
        control
        for control in _walk_controls(screen)
        if isinstance(control, ft.Container)
        and control.on_click is not None
        and "Retry Geocoding" in _control_texts(control)
    )

    retry_button.on_click(None)

    assert retry_calls == [None]
    assert "Needs Review" in _control_texts(screen)


def test_buyer_details_hides_retry_geocoding_after_success() -> None:
    buyer = AdminBuyer(
        "Geocoded Buyer",
        "Rice Mill",
        True,
        "Verified",
        buyer_profile_id="buyer-profile-id",
        geocoding_status="success",
    )

    screen = buyer_details.desktop_screen(1366, 900, buyer)

    assert "Retry Geocoding" not in _control_texts(screen)


def test_live_approval_calls_rpc_and_refreshes_buyer_list(
    monkeypatch, captured_screens
) -> None:
    database = FakeSupabase(_rpc_record())
    repository = SupabaseBuyerRepository(database)
    page = FakePage()
    login.main(page, initial_view="buyer_details", repository=repository)

    captured_screens["buyer_details"][-1]["on_approve_verification"](None)

    assert database.calls == [
        ("admin_list_buyers", None),
        (
            "admin_review_buyer",
            {
                "target_buyer_id": "buyer-profile-id",
                "new_status": "Verified",
                "reason": "",
            },
        ),
        ("admin_list_buyers", None),
    ]
    assert database.list_calls == 2
    updated = captured_screens["buyer_details"][-1]["buyer"]
    assert updated.buyer_verification_status == "Verified"
    assert updated.buyer_verification_reason == ""


def test_admin_buyer_details_wires_retry_geocoding_action(
    captured_screens,
) -> None:
    login.main(
        FakePage(),
        initial_view="buyer_details",
        repository=SupabaseBuyerRepository(FakeSupabase(_rpc_record())),
    )

    assert callable(
        captured_screens["buyer_details"][-1]["on_retry_geocoding"]
    )


def test_geocoding_retry_surfaces_safe_edge_function_failure_reason(
    captured_screens,
) -> None:
    database = FakeSupabase(_rpc_record())

    def fail_geocoding(*_args, **_kwargs):
        raise FunctionsHttpError("Geocoding is not configured.", 500)

    database.functions = SimpleNamespace(invoke=fail_geocoding)
    page = FakePage()
    login.main(
        page,
        initial_view="buyer_details",
        repository=SupabaseBuyerRepository(database),
    )

    captured_screens["buyer_details"][-1]["on_retry_geocoding"](None)

    assert _feedback_text(page) == "Geocoding is not configured."


def test_geocoding_retry_sends_current_admin_session_token(
    monkeypatch, captured_screens,
) -> None:
    database = FakeSupabase(_rpc_record())
    invocations = []
    def fail_geocoding(_name, options):
        invocations.append(options)
        raise FunctionsHttpError("No match.", 422)

    database.functions = SimpleNamespace(invoke=fail_geocoding)
    monkeypatch.setattr(
        login.error_handling,
        "handle_network_error",
        lambda *_args, **_kwargs: None,
    )
    login.main(
        FakePage(),
        initial_view="buyer_details",
        repository=SupabaseBuyerRepository(database),
    )

    captured_screens["buyer_details"][-1]["on_retry_geocoding"](None)

    assert invocations[-1].get("headers") == {
        "Authorization": "Bearer staging-admin-access-token"
    }, invocations


def test_geocoding_retry_reports_needs_review_and_refreshes_buyer(
    monkeypatch, captured_screens,
) -> None:
    database = FakeSupabase(_rpc_record())
    messages = []

    def invoke(function_name, options):
        if function_name == "admin-retry-buyer-geocoding":
            return {
                "status": "needs_review",
                "message": "Multiple matches found; the address needs manual review.",
            }
        return {"status": "success", "contact_number": ""}

    database.functions = SimpleNamespace(invoke=invoke)
    monkeypatch.setattr(
        common,
        "show_feedback",
        lambda _page, message: messages.append(message),
    )
    login.main(
        FakePage(),
        initial_view="buyer_details",
        repository=SupabaseBuyerRepository(database),
    )

    captured_screens["buyer_details"][-1]["on_retry_geocoding"](None)

    assert database.list_calls == 2
    assert any("Geocoding needs review" in message for message in messages)


def test_live_rejection_requires_and_sends_admin_entered_reason(
    monkeypatch, captured_screens
) -> None:
    database = FakeSupabase(_rpc_record())
    repository = SupabaseBuyerRepository(database)
    page = FakePage()
    login.main(page, initial_view="buyer_details", repository=repository)

    captured_screens["buyer_details"][-1]["on_reject_verification"](None)
    rejection_dialog = page.dialogs[-1]
    rejection_dialog.content.value = "Business permit is missing."
    rejection_dialog.actions[1].on_click(None)

    assert database.calls[1] == (
        "admin_review_buyer",
        {
            "target_buyer_id": "buyer-profile-id",
            "new_status": "Rejected",
            "reason": "Business permit is missing.",
        },
    )
    assert database.list_calls == 2
    updated = captured_screens["buyer_details"][-1]["buyer"]
    assert updated.buyer_verification_status == "Rejected"
    assert updated.buyer_verification_reason == "Business permit is missing."


def test_failed_live_review_does_not_refresh_or_report_success(
    monkeypatch, captured_screens
) -> None:
    database = FakeSupabase(_rpc_record(), fail_review=True)
    repository = SupabaseBuyerRepository(database)
    page = FakePage()
    login.main(page, initial_view="buyer_details", repository=repository)

    captured_screens["buyer_details"][-1]["on_approve_verification"](None)

    assert database.list_calls == 1
    assert captured_screens["buyer_details"][-1]["buyer"].buyer_verification_status == (
        "Pending Verification"
    )
    assert "could not be updated" in _feedback_text(page)


def test_preview_buyer_review_still_updates_in_memory(
    monkeypatch, captured_screens
) -> None:
    pending_buyer = AdminBuyer(
        "Preview Rice Mill",
        "Rice Mill",
        True,
        "No Offer",
        buyer_verification_status="Pending Verification",
        email="preview@example.com",
    )
    monkeypatch.setattr(data, "SAMPLE_BUYERS", [pending_buyer])
    page = FakePage()
    login.main(page, initial_view="buyer_details")

    captured_screens["buyer_details"][-1]["on_approve_verification"](None)

    assert captured_screens["buyer_details"][-1]["buyer"].buyer_verification_status == (
        "Verified"
    )
    assert "in this preview" in _feedback_text(page)


def test_live_edit_opens_form_and_saves_buyer_details(
    monkeypatch, captured_screens
) -> None:
    database = FakeSupabase(_rpc_record())

    class TrackingRepository(SupabaseBuyerRepository):
        update_calls = 0

        def update_buyer(self, previous, updated):
            self.update_calls += 1
            database.record.update(
                {
                    "business_name": updated.business_name,
                    "business_type": updated.business_type,
                    "address": updated.address,
                    "contact_number": updated.contact_number,
                    "email": updated.email,
                }
            )

    repository = TrackingRepository(database)
    page = FakePage()
    login.main(page, initial_view="buyer_details", repository=repository)
    callbacks = captured_screens["buyer_details"][-1]

    callbacks["on_edit"](None)
    edit_view = captured_screens["edit_buyer"][-1]
    assert edit_view["include_settings"] is False
    assert edit_view["buyer"].business_name == "Pili Rice Mill"

    edit_view["state"].business_name = "Updated Rice Mill"
    edit_view["state"].business_type = "Palay Trader"
    edit_view["state"].address = "Updated address"
    edit_view["state"].contact_number = "09987654321"
    edit_view["state"].email = "updated@example.com"
    edit_view["on_save"](None)

    assert repository.update_calls == 1
    assert database.list_calls == 2
    updated_buyer = captured_screens["buyer_details"][-1]["buyer"]
    assert updated_buyer.business_name == "Updated Rice Mill"
    assert updated_buyer.business_type == "Palay Trader"
    assert updated_buyer.address == "Updated address"
    assert updated_buyer.contact_number == ""
    assert updated_buyer.email == "updated@example.com"
    assert "details updated" in _feedback_text(page)


def test_failed_live_edit_preserves_edit_form_and_reports_failure(
    monkeypatch, captured_screens
) -> None:
    database = FakeSupabase(_rpc_record())

    class FailingRepository(SupabaseBuyerRepository):
        def update_buyer(self, _previous, _updated):
            raise RuntimeError("The update function is unavailable.")

    page = FakePage()
    login.main(
        page,
        initial_view="buyer_details",
        repository=FailingRepository(database),
    )
    captured_screens["buyer_details"][-1]["on_edit"](None)
    edit_view = captured_screens["edit_buyer"][-1]
    edit_view["state"].business_name = "Unsaved Name"
    edit_view["on_save"](None)

    assert database.list_calls == 1
    assert len(captured_screens["buyer_details"]) == 1
    assert len(captured_screens["edit_buyer"]) == 1
    assert "could not be updated" in _feedback_text(page)


@pytest.mark.parametrize(
    ("starting_active", "expected_active", "expected_action"),
    [(True, False, "deactivated"), (False, True, "activated")],
)
def test_live_activation_changes_use_profile_id_and_refresh_without_update(
    monkeypatch,
    captured_screens,
    starting_active: bool,
    expected_active: bool,
    expected_action: str,
) -> None:
    database = FakeSupabase(
        _rpc_record(
            is_active=starting_active,
            verification_status="Rejected",
            rejection_reason="Missing permit",
            offer_id="offer-id",
            offer_status="Pending Admin Verification",
            buying_price_per_kg=23.5,
            max_accepted_quantity_kg=2500,
            payment_method="Cash upon weighing",
            requirements="Moisture below 14%",
        )
    )

    class TrackingRepository(SupabaseBuyerRepository):
        update_calls = 0

        def update_buyer(self, previous, updated):
            self.update_calls += 1
            raise AssertionError("Activation must not use update_buyer")

    repository = TrackingRepository(database)
    page = FakePage()
    login.main(page, initial_view="buyer_details", repository=repository)
    captured_screens["buyer_details"][-1]["on_deactivate"](None)

    assert database.calls == [
        ("admin_list_buyers", None),
        (
            "admin_set_buyer_active",
            {
                "target_buyer_id": "buyer-profile-id",
                "new_is_active": expected_active,
            },
        ),
        ("admin_list_buyers", None),
    ]
    assert database.list_calls == 2
    assert repository.update_calls == 0

    updated = captured_screens["buyer_details"][-1]["buyer"]
    assert updated.active is expected_active
    assert updated.buyer_verification_status == "Rejected"
    assert updated.buyer_verification_reason == "Missing permit"
    assert updated.offer_submitted is True
    assert updated.offer_status == "Pending"
    assert updated.offer_price == "₱23.50 / kg"
    assert updated.accepted_quantity == "2,500 kg"
    assert updated.payment_conditions == "Cash upon weighing"
    assert updated.offer_requirements == "Moisture below 14%"
    assert expected_action in _feedback_text(page)


def test_failed_live_activation_preserves_previous_ui_state(
    monkeypatch, captured_screens
) -> None:
    database = FakeSupabase(_rpc_record(), fail_activation=True)
    repository = SupabaseBuyerRepository(database)
    page = FakePage()
    login.main(page, initial_view="buyer_details", repository=repository)
    previous_screen = captured_screens["buyer_details"][-1]

    previous_screen["on_deactivate"](None)

    assert database.list_calls == 1
    assert captured_screens["buyer_details"] == [previous_screen]
    assert previous_screen["buyer"].active is True
    assert "could not be changed" in _feedback_text(page)


def test_inactive_buyer_details_expose_reactivation_action() -> None:
    inactive_buyer = AdminBuyer(
        "Inactive Rice Mill",
        "Rice Mill",
        False,
        "No Offer",
    )

    actions = buyer_details._actions(
        1,
        inactive_buyer,
        None,
        None,
        None,
        None,
    )
    activation_button = actions.controls[-1].controls[1]

    assert activation_button.content.controls[1].value == "Reactivate"


def test_preview_deactivation_and_reactivation_keep_account_and_buyer_in_sync(
    monkeypatch, captured_screens
) -> None:
    preview_account = account_preview.PreviewAccount(
        "buyer",
        "buyer.preview.activation-test",
        verification_status="Rejected",
        business_name="Preview Rice Mill",
        business_type="Rice Mill",
        email="activation-preview@example.com",
    )
    monkeypatch.setitem(
        account_preview.ACCOUNTS,
        preview_account.identifier,
        preview_account,
    )
    preview_buyer = AdminBuyer(
        business_name=preview_account.business_name,
        business_type=preview_account.business_type,
        active=True,
        offer_status="Pending",
        offer_price="₱23.50 / kg",
        accepted_quantity="2,500 kg",
        payment_conditions="Cash upon weighing",
        buyer_verification_status="Rejected",
        buyer_verification_reason="Missing permit",
        offer_submitted=True,
        account_identifier=preview_account.identifier,
        offer_requirements="Moisture below 14%",
    )
    monkeypatch.setattr(data, "SAMPLE_BUYERS", [preview_buyer])
    page = FakePage()
    login.main(page, initial_view="buyer_details")

    captured_screens["buyer_details"][-1]["on_deactivate"](None)

    deactivated = captured_screens["buyer_details"][-1]["buyer"]
    assert preview_account.active is False
    assert deactivated.active is False
    assert deactivated.buyer_verification_status == "Rejected"
    assert deactivated.buyer_verification_reason == "Missing permit"
    assert deactivated.offer_status == "Pending"
    assert deactivated.offer_price == "₱23.50 / kg"
    assert deactivated.accepted_quantity == "2,500 kg"
    assert deactivated.payment_conditions == "Cash upon weighing"
    assert deactivated.offer_requirements == "Moisture below 14%"
    assert "deactivated in this preview" in _feedback_text(page)

    captured_screens["buyer_details"][-1]["on_deactivate"](None)

    reactivated = captured_screens["buyer_details"][-1]["buyer"]
    assert preview_account.active is True
    assert reactivated.active is True
    assert reactivated.buyer_verification_status == "Rejected"
    assert reactivated.buyer_verification_reason == "Missing permit"
    assert reactivated.offer_status == "Pending"
    assert reactivated.offer_price == "₱23.50 / kg"
    assert reactivated.accepted_quantity == "2,500 kg"
    assert reactivated.payment_conditions == "Cash upon weighing"
    assert reactivated.offer_requirements == "Moisture below 14%"
    assert "activated in this preview" in _feedback_text(page)


def test_live_offer_management_uses_current_supabase_offers_without_samples(
    monkeypatch, captured_screens
) -> None:
    record = _rpc_record(
        offer_id="current-offer-id",
        offer_status="Pending Admin Verification",
        buying_price_per_kg=23.5,
        max_accepted_quantity_kg=2500,
        payment_method="Cash upon weighing",
        requirements="Clean and dry palay",
        submitted_at="2026-12-03T10:00:00Z",
    )
    database = FakeSupabase(record)
    repository = SupabaseBuyerRepository(database)
    page = FakePage()
    login.main(page, initial_view="offer_management", repository=repository)
    page.run_pending_tasks()

    [offer] = captured_screens["managed_offers"][-1][0]
    assert offer.offer_id == "current-offer-id"
    assert offer.buyer_profile_id == "buyer-profile-id"
    assert offer.status == "Pending Admin Verification"
    assert offer.buying_price == "₱23.50 / kg"
    assert offer.accepted_quantity == "2,500 kg"
    assert offer.payment_conditions == "Cash upon weighing"
    assert offer.requirements == "Clean and dry palay"
    assert offer.submitted_at == "2026-12-03T10:00:00Z"
    assert offer.last_updated == ""
    assert database.calls == [
        ("admin_list_buyers", None),
        ("admin_list_buyers", None),
    ]


def test_live_pending_offer_list_uses_only_current_pending_offers(
    monkeypatch, captured_screens
) -> None:
    database = FakeSupabase(
        _rpc_record(
            offer_id="current-offer-id",
            offer_status="Pending Admin Verification",
            buying_price_per_kg=23.5,
            max_accepted_quantity_kg=2500,
            payment_method="Cash upon weighing",
            requirements="Clean and dry palay",
            submitted_at="2026-12-03T10:00:00Z",
        )
    )
    page = FakePage()
    login.main(
        page,
        initial_view="pending_submissions",
        repository=SupabaseBuyerRepository(database),
    )
    page.run_pending_tasks()

    [offer] = captured_screens["pending_offers"][-1][0]

    assert offer.offer_id == "current-offer-id"
    assert offer.buyer_profile_id == "buyer-profile-id"
    assert offer.status == "Pending Admin Verification"
    assert offer.last_updated == ""
    assert database.list_calls == 2


@pytest.mark.parametrize(
    ("action", "new_status", "success_message"),
    [
        ("on_approve", "Verified", "Offer approved."),
        ("on_return", "Needs Confirmation", "Offer returned for correction."),
    ],
)
def test_live_offer_review_uses_offer_id_and_refreshes_records(
    monkeypatch,
    captured_screens,
    action: str,
    new_status: str,
    success_message: str,
) -> None:
    database = FakeSupabase(
        _rpc_record(
            offer_id="current-offer-id",
            offer_status="Pending Admin Verification",
            buying_price_per_kg=23.5,
            max_accepted_quantity_kg=2500,
            payment_method="Cash upon weighing",
            requirements="Clean and dry palay",
            submitted_at="2026-12-03T10:00:00Z",
        )
    )
    page = FakePage()
    login.main(
        page,
        initial_view="offers",
        repository=SupabaseBuyerRepository(database),
    )
    page.run_pending_tasks()
    callbacks = captured_screens["offer_actions"][-1]

    callbacks[action](None)
    page.run_pending_tasks()

    assert database.calls == [
        ("admin_list_buyers", None),
        ("admin_list_buyers", None),
        (
            "admin_review_offer",
            {
                "target_offer_id": "current-offer-id",
                "new_status": new_status,
                "note": None,
            },
        ),
        ("admin_list_buyers", None),
        ("admin_list_buyers", None),
    ]
    assert database.record["offer_status"] == new_status
    assert database.list_calls == 4
    assert captured_screens["offer_actions"][-1]["offers"] == []
    assert _feedback_text(page) == success_message

    reload_page = FakePage()
    login.main(
        reload_page,
        initial_view="offer_management",
        repository=SupabaseBuyerRepository(database),
    )
    reload_page.run_pending_tasks()
    [reloaded_offer] = captured_screens["managed_offers"][-1][0]
    assert reloaded_offer.offer_id == "current-offer-id"
    assert reloaded_offer.status == new_status


def test_failed_live_offer_review_keeps_pending_status_and_does_not_refresh(
    monkeypatch, captured_screens
) -> None:
    database = FakeSupabase(
        _rpc_record(
            offer_id="current-offer-id",
            offer_status="Pending Admin Verification",
            buying_price_per_kg=23.5,
            max_accepted_quantity_kg=2500,
            payment_method="Cash upon weighing",
            requirements="Clean and dry palay",
            submitted_at="2026-12-03T10:00:00Z",
        ),
        fail_offer_review=True,
    )
    page = FakePage()
    login.main(
        page,
        initial_view="offers",
        repository=SupabaseBuyerRepository(database),
    )
    page.run_pending_tasks()
    original_screen = captured_screens["offer_actions"][-1]

    original_screen["on_approve"](None)

    assert database.calls[-1] == (
        "admin_review_offer",
        {
            "target_offer_id": "current-offer-id",
            "new_status": "Verified",
            "note": None,
        },
    )
    assert database.record["offer_status"] == "Pending Admin Verification"
    assert database.list_calls == 2
    assert captured_screens["offer_actions"] == [original_screen]
    assert "could not be completed" in _feedback_text(page)


def test_managed_offer_opens_details_and_rejection_records_reason(
    monkeypatch, captured_screens
) -> None:
    database = FakeSupabase(
        _rpc_record(
            offer_id="current-offer-id",
            offer_status="Pending Admin Verification",
            buying_price_per_kg=23.5,
            max_accepted_quantity_kg=2500,
            payment_method="Cash upon weighing",
            requirements="Arrange pickup at the buyer's warehouse.",
            submitted_at="2026-12-03T10:00:00Z",
        )
    )
    page = FakePage()
    login.main(
        page,
        initial_view="offer_management",
        repository=SupabaseBuyerRepository(database),
    )
    page.run_pending_tasks()
    [managed_offer] = captured_screens["managed_offers"][-1][0]
    open_details = captured_screens["managed_offers"][-1][1]["on_select"]
    open_details(managed_offer)(None)

    details = captured_screens["offer_actions"][-1]
    assert details["current_offer"].offer_id == "current-offer-id"
    assert details["current_offer"].requirements == (
        "Arrange pickup at the buyer's warehouse."
    )
    details["on_reject"](None)
    rejection_dialog = page.dialogs[-1]
    rejection_dialog.content.value = "Delivery terms are incomplete."
    rejection_dialog.actions[1].on_click(None)
    page.run_pending_tasks()

    assert database.calls[-3:] == [
        (
            "admin_review_offer",
            {
                "target_offer_id": "current-offer-id",
                "new_status": "Rejected",
                "note": "Delivery terms are incomplete.",
            },
        ),
        ("admin_list_buyers", None),
        ("admin_list_buyers", None),
    ]
    assert database.record["offer_status"] == "Rejected"
    assert database.record["status_note"] == "Delivery terms are incomplete."
    [updated_offer] = captured_screens["managed_offers"][-1][0]
    assert updated_offer.status == "Rejected"
    assert updated_offer.status_note == "Delivery terms are incomplete."

    reload_page = FakePage()
    login.main(
        reload_page,
        initial_view="offer_management",
        repository=SupabaseBuyerRepository(database),
    )
    reload_page.run_pending_tasks()
    [reloaded_offer] = captured_screens["managed_offers"][-1][0]
    assert reloaded_offer.status == "Rejected"
    assert reloaded_offer.status_note == "Delivery terms are incomplete."


def test_preview_offer_review_still_uses_preview_store(
    monkeypatch, captured_screens
) -> None:
    monkeypatch.setattr(offer_preview, "_OFFERS", {})
    monkeypatch.setattr(data, "SAMPLE_PENDING_OFFERS", [])
    preview_offer = offer_preview.save_offer(
        "preview-buyer",
        buying_price="22.50",
        accepted_quantity="1500",
        payment_method="Cash upon weighing",
        requirements="Clean and dry",
    )
    page = FakePage()
    login.main(page, initial_view="offers")
    initial_screen = captured_screens["offer_actions"][-1]
    [pending_offer] = initial_screen["offers"]

    initial_screen["on_select"](pending_offer)(None)
    captured_screens["offer_actions"][-1]["on_approve"](None)

    assert offer_preview.get_offer(preview_offer.buyer_identifier).status == (
        offer_preview.VERIFIED
    )
    assert "frontend preview" in _feedback_text(page)
