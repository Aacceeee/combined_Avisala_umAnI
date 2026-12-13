from __future__ import annotations

import asyncio
from types import SimpleNamespace

import flet as ft
import pytest

import security.authentication as authentication
import main
import services.password_recovery as password_recovery
import data.supabase_client as supabase_client


class FakePage:
    def __init__(self) -> None:
        self.width = 393
        self.height = 852
        self.controls: list[ft.Control] = []
        self.dialogs: list[ft.Control] = []
        self.overlay: list[ft.Control] = []
        self.tasks = []

    def add(self, *controls: ft.Control) -> None:
        self.controls.extend(controls)

    def clean(self) -> None:
        self.controls.clear()

    def update(self) -> None:
        pass

    def show_dialog(self, dialog: ft.Control) -> None:
        self.dialogs.append(dialog)

    def pop_dialog(self) -> None:
        self.dialogs.pop()

    def run_task(self, handler, *args, **kwargs) -> None:
        if handler.__name__ == "auto_dismiss":
            return
        self.tasks.append(handler(*args, **kwargs))

    def run_pending_tasks(self) -> None:
        while self.tasks:
            asyncio.run(self.tasks.pop(0))


class InactiveBuyerQuery:
    def select(self, _columns: str) -> InactiveBuyerQuery:
        return self

    def eq(self, _column: str, _value: str) -> InactiveBuyerQuery:
        return self

    def maybe_single(self) -> InactiveBuyerQuery:
        return self

    def execute(self) -> SimpleNamespace:
        return SimpleNamespace(data={"is_active": False})


class FakeSupabase:
    def __init__(self) -> None:
        self.signed_out = False
        self.reset_requests = []
        self.reset_error = None
        self.client_flow_types = []
        self.auth = SimpleNamespace(
            sign_out=self.sign_out,
            reset_password_for_email=self.reset_password_for_email,
        )

    def sign_out(self, _options=None) -> None:
        self.signed_out = True

    def reset_password_for_email(self, email, options=None) -> None:
        self.reset_requests.append((email, options))
        if self.reset_error is not None:
            raise self.reset_error

    def get_for_flow_type(self, flow_type="pkce"):
        self.client_flow_types.append(flow_type)
        return self

    def rpc(self, function_name: str, _arguments=None):
        if function_name == "has_permission":
            result = True
        elif function_name == "revoke_current_auth_session":
            result = True
        else:
            raise AssertionError(f"Unexpected RPC {function_name!r}")

        class FakeRpcQuery:
            def execute(inner_self):
                return SimpleNamespace(data=result)

        return FakeRpcQuery()

    def table(self, name: str) -> InactiveBuyerQuery:
        assert name == "buyer_profiles"
        return InactiveBuyerQuery()


def _walk(control: ft.Control):
    yield control
    content = getattr(control, "content", None)
    if content is not None:
        yield from _walk(content)
    for child in getattr(control, "controls", []) or []:
        yield from _walk(child)


def _fill_valid_buyer_registration(page: FakePage) -> None:
    values = {
        "Enter business name...": "Test Rice Trading",
        "Enter address or location...": "451 Rice Road, Quezon City",
        "Enter account holder's full name...": "Jane Doe",
        "Enter phone number...": "09123456789",
        "Enter email address...": "jane@example.com",
        "Choose a username...": "janedoe",
        "Create a password...": "StrongPassword123!",
        "Re-enter your password...": "StrongPassword123!",
    }
    for control in _walk(page.controls[0]):
        if isinstance(control, ft.TextField) and control.hint_text in values:
            control.value = values[control.hint_text]
            control.on_change(SimpleNamespace(control=control))
        elif isinstance(control, ft.Dropdown):
            control.value = "Palay Trader"
            control.on_select(SimpleNamespace(control=control))


def test_buyer_signup_does_not_require_contact_encryption_service(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("UMANI_ENCRYPTION_SERVICE_URL", "")
    signup_calls = []

    def fail_signup(_payload) -> None:
        signup_calls.append(True)
        raise RuntimeError("Supabase rejected the signup.")

    monkeypatch.setattr(
        supabase_client,
        "get_supabase_client",
        lambda: SimpleNamespace(auth=SimpleNamespace(sign_up=fail_signup)),
    )

    page = FakePage()
    main.main(page, start_view="buyer_registration")
    from views.buyer_portal import common as buyer_common

    feedback: list[str] = []
    monkeypatch.setattr(
        buyer_common,
        "show_feedback",
        lambda _page, message: feedback.append(message),
    )
    _fill_valid_buyer_registration(page)
    submit = next(
        control
        for control in _walk(page.controls[0])
        if isinstance(control, ft.Container)
        and getattr(control, "on_click", None) is not None
        and any(
            isinstance(child, ft.Text)
            and child.value == "Create Buyer Account"
            for child in _walk(control)
        )
    )

    submit.on_click(None)

    processing_submit = next(
        control
        for control in _walk(page.controls[0])
        if isinstance(control, ft.Container)
        and getattr(control, "on_click", None) is None
        and any(
            isinstance(child, ft.Text)
            and child.value == "Creating account..."
            for child in _walk(control)
        )
    )
    assert processing_submit.on_click is None
    submit.on_click(None)
    page.run_pending_tasks()

    assert signup_calls
    assert not any("secure contact protection" in message for message in feedback)
    assert not any(
        isinstance(control, ft.TextField)
        and control.hint_text == "Enter phone number..."
        for control in _walk(page.controls[0])
    )


def test_buyer_signup_can_be_retried_after_auth_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    signup_calls = []

    def fail_signup(_payload) -> None:
        signup_calls.append(True)
        raise RuntimeError("Supabase rejected the signup.")

    monkeypatch.setattr(
        supabase_client,
        "get_supabase_client",
        lambda: SimpleNamespace(auth=SimpleNamespace(sign_up=fail_signup)),
    )

    page = FakePage()
    main.main(page, start_view="buyer_registration")
    from views.buyer_portal import common as buyer_common

    feedback: list[str] = []
    monkeypatch.setattr(
        buyer_common,
        "show_feedback",
        lambda _page, message: feedback.append(message),
    )
    _fill_valid_buyer_registration(page)
    submit = next(
        control
        for control in _walk(page.controls[0])
        if isinstance(control, ft.Container)
        and getattr(control, "on_click", None) is not None
        and any(
            isinstance(child, ft.Text)
            and child.value == "Create Buyer Account"
            for child in _walk(control)
        )
    )

    submit.on_click(None)
    page.run_pending_tasks()
    submit.on_click(None)
    page.run_pending_tasks()

    assert len(signup_calls) == 2
    assert all(
        "Supabase rejected the signup." not in message
        for message in feedback
    )


def test_buyer_signup_does_not_send_contact_number_in_auth_metadata(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    signup_payloads = []
    supabase = SimpleNamespace(
        auth=SimpleNamespace(
            sign_up=lambda payload: (
                signup_payloads.append(payload)
                or SimpleNamespace(
                    user=SimpleNamespace(id="user-id", identities=[SimpleNamespace()]),
                    session=None,
                )
            )
        ),
        table=lambda _name: SimpleNamespace(
            select=lambda _columns: SimpleNamespace(
                eq=lambda _column, _value: SimpleNamespace(
                    maybe_single=lambda: SimpleNamespace(
                        execute=lambda: SimpleNamespace(data={"id": "profile-id"})
                    )
                )
            )
        ),
    )
    monkeypatch.setattr(supabase_client, "get_supabase_client", lambda: supabase)

    page = FakePage()
    main.main(page, start_view="buyer_registration")
    _fill_valid_buyer_registration(page)
    submit = next(
        control
        for control in _walk(page.controls[0])
        if isinstance(control, ft.Container)
        and getattr(control, "on_click", None) is not None
        and any(
            isinstance(child, ft.Text)
            and child.value == "Create Buyer Account"
            for child in _walk(control)
        )
    )

    submit.on_click(None)
    page.run_pending_tasks()

    assert len(signup_payloads) == 1
    metadata = signup_payloads[0]["options"]["data"]
    assert "contact_number" not in metadata
    [notice] = page.overlay
    assert isinstance(notice, ft.Container)
    assert notice.top == 18
    notice_text = " ".join(
        control.value
        for control in _walk(notice)
        if isinstance(control, ft.Text)
    )
    assert "confirm your account" in notice_text
    notice.content.controls[-1].on_click(None)
    assert page.overlay == []


def test_farmer_signup_enforces_the_configured_password_policy(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        supabase_client,
        "get_supabase_client",
        lambda: pytest.fail("Supabase signup must not run for an invalid password."),
    )

    page = FakePage()
    main.main(page, start_view="farmer_registration")
    values = {
        "Enter your full name": "Jane Doe",
        "Enter your email address": "jane@example.com",
        "Choose a username": "janedoe",
        "Create a password": "password",
        "Re-enter your password": "password",
    }
    for control in _walk(page.controls[0]):
        if isinstance(control, ft.TextField) and control.hint_text in values:
            control.value = values[control.hint_text]
            control.on_change(SimpleNamespace(control=control))
    submit = next(
        control
        for control in _walk(page.controls[0])
        if isinstance(control, ft.Container)
        and getattr(control, "on_click", None) is not None
        and getattr(control.on_click, "__name__", "") == "on_register_farmer"
    )

    submit.on_click(None)

    assert any(
        isinstance(control, ft.Text)
        and "12 characters" in (control.value or "")
        for control in _walk(page.controls[0])
    )


@pytest.mark.parametrize(
    ("field_hint", "field_value", "expected_error"),
    [
        ("Enter your full name", "Jane2 Doe", "valid full name"),
        ("Choose a username", "jane doe", "3-30 characters"),
    ],
)
def test_farmer_signup_validates_name_and_username_before_auth(
    monkeypatch: pytest.MonkeyPatch,
    field_hint: str,
    field_value: str,
    expected_error: str,
) -> None:
    monkeypatch.setattr(
        supabase_client,
        "get_supabase_client",
        lambda: pytest.fail("Supabase signup must not run for invalid fields."),
    )

    page = FakePage()
    main.main(page, start_view="farmer_registration")
    values = {
        "Enter your full name": "Jane Doe",
        "Enter your email address": "jane@example.com",
        "Choose a username": "janedoe",
        "Create a password": "StrongPassword123!",
        "Re-enter your password": "StrongPassword123!",
    }
    values[field_hint] = field_value
    for control in _walk(page.controls[0]):
        if isinstance(control, ft.TextField) and control.hint_text in values:
            control.value = values[control.hint_text]
            control.on_change(SimpleNamespace(control=control))
    submit = next(
        control
        for control in _walk(page.controls[0])
        if isinstance(control, ft.Container)
        and getattr(control, "on_click", None) is not None
        and getattr(control.on_click, "__name__", "") == "on_register_farmer"
    )

    submit.on_click(None)

    assert isinstance(page.dialogs[-1], ft.SnackBar)
    assert expected_error in page.dialogs[-1].content.value


def test_farmer_signup_maps_duplicate_username_to_friendly_message(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from views.farmer_portal import account_preview

    monkeypatch.setattr(account_preview, "find_account", lambda _identifier: None)
    error = RuntimeError(
        "duplicate key value violates unique constraint profiles_username_key"
    )
    error.code = "23505"
    signup_calls = []

    def fail_signup(_payload) -> None:
        signup_calls.append(True)
        raise error

    monkeypatch.setattr(
        supabase_client,
        "get_supabase_client",
        lambda: SimpleNamespace(auth=SimpleNamespace(sign_up=fail_signup)),
    )
    page = FakePage()
    main.main(page, start_view="farmer_registration")
    values = {
        "Enter your full name": "Jane Doe",
        "Enter your email address": "jane@example.com",
        "Choose a username": "janedoe",
        "Create a password": "StrongPassword123!",
        "Re-enter your password": "StrongPassword123!",
    }
    for control in _walk(page.controls[0]):
        if isinstance(control, ft.TextField) and control.hint_text in values:
            control.value = values[control.hint_text]
            control.on_change(SimpleNamespace(control=control))
    submit = next(
        control
        for control in _walk(page.controls[0])
        if isinstance(control, ft.Container)
        and getattr(control, "on_click", None) is not None
        and getattr(control.on_click, "__name__", "") == "on_register_farmer"
    )

    submit.on_click(None)

    assert signup_calls
    assert isinstance(page.dialogs[-1], ft.SnackBar)
    assert page.dialogs[-1].content.value == "That username is already in use."
    assert "profiles_username_key" not in page.dialogs[-1].content.value


def test_farmer_signup_sends_required_auth_metadata(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from views.farmer_portal import account_preview

    monkeypatch.setattr(account_preview, "find_account", lambda _identifier: False)
    signup_payloads = []
    supabase = SimpleNamespace(
        auth=SimpleNamespace(
            sign_up=lambda payload: (
                signup_payloads.append(payload)
                or SimpleNamespace(
                    user=SimpleNamespace(identities=[SimpleNamespace()])
                )
            )
        )
    )
    monkeypatch.setattr(supabase_client, "get_supabase_client", lambda: supabase)

    page = FakePage()
    main.main(page, start_view="farmer_registration")
    values = {
        "Enter your full name": "Jane Doe",
        "Enter your email address": "jane@example.com",
        "Choose a username": "janedoe",
        "Create a password": "StrongPassword123!",
        "Re-enter your password": "StrongPassword123!",
    }
    for control in _walk(page.controls[0]):
        if isinstance(control, ft.TextField) and control.hint_text in values:
            control.value = values[control.hint_text]
            control.on_change(SimpleNamespace(control=control))
    submit = next(
        control
        for control in _walk(page.controls[0])
        if isinstance(control, ft.Container)
        and getattr(control, "on_click", None) is not None
        and getattr(control.on_click, "__name__", "") == "on_register_farmer"
    )

    submit.on_click(None)
    page.run_pending_tasks()

    assert len(signup_payloads) == 1
    assert signup_payloads[0]["options"]["data"] == {
        "role": "farmer",
        "username": "janedoe",
        "full_name": "Jane Doe",
    }
    [notice] = page.overlay
    assert isinstance(notice, ft.Container)
    notice_text = " ".join(
        control.value
        for control in _walk(notice)
        if isinstance(control, ft.Text)
    )
    assert "confirm your account" in notice_text


def test_auditor_registration_creates_a_pending_request_without_a_role(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from views.farmer_portal import account_preview

    monkeypatch.setattr(account_preview, "find_account", lambda _identifier: False)
    signup_payloads = []
    supabase = SimpleNamespace(
        auth=SimpleNamespace(
            sign_up=lambda payload: (
                signup_payloads.append(payload)
                or SimpleNamespace(
                    user=SimpleNamespace(identities=[SimpleNamespace()]),
                    session=None,
                )
            )
        )
    )
    monkeypatch.setattr(supabase_client, "get_supabase_client", lambda: supabase)

    page = FakePage()
    main.main(page, start_view="auditor_registration")
    values = {
        "Enter your full name": "Alex Auditor",
        "Enter your email address": "auditor@example.com",
        "Choose a username": "alexauditor",
        "Create a password": "StrongPassword123!",
        "Re-enter your password": "StrongPassword123!",
    }
    for control in _walk(page.controls[0]):
        if isinstance(control, ft.TextField) and control.hint_text in values:
            control.value = values[control.hint_text]
            control.on_change(SimpleNamespace(control=control))
    submit = next(
        control
        for control in _walk(page.controls[0])
        if isinstance(control, ft.Container)
        and getattr(control, "on_click", None) is not None
        and getattr(control.on_click, "__name__", "") == "on_register_auditor"
    )

    submit.on_click(None)

    assert signup_payloads[0]["options"]["data"] == {
        "role": "auditor_request",
        "username": "alexauditor",
        "full_name": "Alex Auditor",
    }
    [notice] = page.overlay
    notice_text = " ".join(
        control.value
        for control in _walk(notice)
        if isinstance(control, ft.Text)
    )
    assert "until an Admin approves" in notice_text


def test_farmer_signup_failure_is_logged(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    from views.farmer_portal import account_preview

    monkeypatch.setattr(account_preview, "find_account", lambda _identifier: False)

    def fail_signup(_payload) -> None:
        raise RuntimeError("Database error saving new user")

    monkeypatch.setattr(
        supabase_client,
        "get_supabase_client",
        lambda: SimpleNamespace(auth=SimpleNamespace(sign_up=fail_signup)),
    )

    page = FakePage()
    main.main(page, start_view="farmer_registration")
    values = {
        "Enter your full name": "Jane Doe",
        "Enter your email address": "jane@example.com",
        "Choose a username": "janedoe",
        "Create a password": "StrongPassword123!",
        "Re-enter your password": "StrongPassword123!",
    }
    for control in _walk(page.controls[0]):
        if isinstance(control, ft.TextField) and control.hint_text in values:
            control.value = values[control.hint_text]
            control.on_change(SimpleNamespace(control=control))
    submit = next(
        control
        for control in _walk(page.controls[0])
        if isinstance(control, ft.Container)
        and getattr(control, "on_click", None) is not None
        and getattr(control.on_click, "__name__", "") == "on_register_farmer"
    )

    submit.on_click(None)

    assert "Farmer signup failed during Supabase Auth signup." in caplog.text
    assert "Database error saving new user" in caplog.text


@pytest.mark.parametrize("deactivation_stage", ["auth_status", "buyer_profile"])
def test_deactivated_account_shows_snackbar(
    monkeypatch: pytest.MonkeyPatch,
    deactivation_stage: str,
) -> None:
    monkeypatch.setenv("UMANI_CONTACT_PROTECTION_ENABLED", "false")
    supabase = FakeSupabase()
    monkeypatch.setattr(
        password_recovery,
        "start_application_recovery_server",
        lambda _client_factory: None,
    )
    monkeypatch.setattr(supabase_client, "get_supabase_client", lambda: supabase)
    if deactivation_stage == "auth_status":
        def reject_deactivated_account(*_args):
            raise authentication.AccountDeactivatedError()

        monkeypatch.setattr(
            authentication,
            "authenticate_user",
            reject_deactivated_account,
        )
    else:
        monkeypatch.setattr(
            authentication,
            "authenticate_user",
            lambda *_args: authentication.AuthenticatedAccount(
                user_id="buyer-user-id",
                role="buyer",
            ),
        )

    page = FakePage()
    main.main(page, start_view="login")
    sign_in_wrapper = next(
        control
        for control in _walk(page.controls[0])
        if isinstance(control, ft.Container) and control.top == 529
    )
    sign_in_button = next(
        control
        for control in _walk(sign_in_wrapper)
        if getattr(control, "on_click", None) is not None
    )
    for control in _walk(page.controls[0]):
        if isinstance(control, ft.TextField):
            if control.hint_text == "Email address":
                control.value = "buyer@example.com"
                control.on_change(SimpleNamespace(control=control))
            elif control.hint_text == "Password":
                control.value = "test-password"
                control.on_change(SimpleNamespace(control=control))
    sign_in_button.on_click(None)
    page.run_pending_tasks()

    visible_messages = {
        control.value
        for control in _walk(page.controls[0])
        if isinstance(control, ft.Text)
    }
    assert authentication.ACCOUNT_DEACTIVATED_MESSAGE not in visible_messages
    assert len(page.dialogs) == 1
    assert isinstance(page.dialogs[0], ft.SnackBar)
    assert (
        page.dialogs[0].content.value
        == authentication.ACCOUNT_DEACTIVATED_MESSAGE
    )
    if deactivation_stage == "buyer_profile":
        assert supabase.signed_out


def test_login_shows_lockout_feedback_and_ignores_duplicate_clicks(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = []

    def reject_locked_login(*_args):
        calls.append(True)
        raise authentication.AuthenticationError(
            authentication.LOGIN_LOCKOUT_MESSAGE
        )

    monkeypatch.setattr(
        password_recovery,
        "start_application_recovery_server",
        lambda _client_factory: None,
    )
    monkeypatch.setattr(supabase_client, "get_supabase_client", lambda: FakeSupabase())
    monkeypatch.setattr(authentication, "authenticate_user", reject_locked_login)

    page = FakePage()
    main.main(page, start_view="login")
    for control in _walk(page.controls[0]):
        if isinstance(control, ft.TextField):
            if control.hint_text == "Email address":
                control.value = "buyer@example.com"
                control.on_change(SimpleNamespace(control=control))
            elif control.hint_text == "Password":
                control.value = "test-password"
                control.on_change(SimpleNamespace(control=control))

    sign_in_wrapper = next(
        control
        for control in _walk(page.controls[0])
        if isinstance(control, ft.Container) and control.top == 529
    )
    sign_in_button = next(
        control
        for control in _walk(sign_in_wrapper)
        if getattr(control, "on_click", None) is not None
    )
    sign_in_button.on_click(None)

    visible_messages = {
        control.value
        for control in _walk(page.controls[0])
        if isinstance(control, ft.Text)
    }
    assert "Checking your sign-in..." in visible_messages
    assert "Signing in..." in visible_messages

    sign_in_button.on_click(None)
    page.run_pending_tasks()

    visible_messages = {
        control.value
        for control in _walk(page.controls[0])
        if isinstance(control, ft.Text)
    }
    assert calls == [True]
    assert authentication.LOGIN_LOCKOUT_MESSAGE in visible_messages
    assert "15 minutes" in authentication.LOGIN_LOCKOUT_MESSAGE


def test_login_validates_missing_email_or_password_before_network_call(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = []
    monkeypatch.setattr(
        password_recovery,
        "start_application_recovery_server",
        lambda _client_factory: None,
    )
    monkeypatch.setattr(
        authentication,
        "authenticate_user",
        lambda *_args: calls.append(True),
    )

    page = FakePage()
    main.main(page, start_view="login")
    sign_in_wrapper = next(
        control
        for control in _walk(page.controls[0])
        if isinstance(control, ft.Container) and control.top == 529
    )
    sign_in_button = next(
        control
        for control in _walk(sign_in_wrapper)
        if getattr(control, "on_click", None) is not None
    )
    sign_in_button.on_click(None)

    visible_messages = {
        control.value
        for control in _walk(page.controls[0])
        if isinstance(control, ft.Text)
    }
    assert "Enter your email address." in visible_messages
    assert calls == []


@pytest.mark.parametrize(("width", "height"), [(393, 852), (1280, 900)])
def test_login_status_banner_stays_above_glass_panel(
    width: int,
    height: int,
) -> None:
    page = FakePage()
    page.width = width
    page.height = height
    main.main(
        page,
        start_view="login",
        notice=authentication.LOGIN_LOCKOUT_MESSAGE,
    )

    banner = next(
        control
        for control in _walk(page.controls[0])
        if isinstance(control, ft.Container)
        and getattr(control, "bgcolor", None) == "#4B1E1E"
    )
    scale = min(width / main.FRAME_WIDTH, height / main.FRAME_HEIGHT, 1.15)
    assert banner.top + banner.height <= 151 * scale


def _click_forgot_password(page: FakePage, email: str) -> None:
    email_field = next(
        control
        for control in _walk(page.controls[0])
        if isinstance(control, ft.TextField)
        and control.hint_text == "Email address"
    )
    email_field.value = email
    email_field.on_change(SimpleNamespace(control=email_field))
    forgot_wrapper = next(
        control
        for control in _walk(page.controls[0])
        if isinstance(control, ft.Container)
        and control.top == 492
    )
    forgot_password = next(
        control
        for control in _walk(forgot_wrapper)
        if getattr(control, "on_click", None) is not None
    )
    forgot_password.on_click(None)


def _prepare_recovery_page(
    monkeypatch: pytest.MonkeyPatch,
    supabase: FakeSupabase,
) -> FakePage:
    monkeypatch.setattr(
        password_recovery,
        "start_application_recovery_server",
        lambda _client_factory: None,
    )
    monkeypatch.setattr(
        supabase_client,
        "get_supabase_client",
        supabase.get_for_flow_type,
    )
    page = FakePage()
    main.main(
        page,
        start_view="login",
        recovery_callback_factory=lambda _client_factory: None,
    )
    return page


def test_flet_page_starts_and_rechecks_callback_before_sending_email(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    supabase = FakeSupabase()
    callback_starts = []
    monkeypatch.setattr(main.ft, "Page", FakePage)
    monkeypatch.setattr(
        password_recovery,
        "start_application_recovery_server",
        lambda client_factory: callback_starts.append(client_factory),
    )
    monkeypatch.setattr(
        supabase_client,
        "get_supabase_client",
        supabase.get_for_flow_type,
    )
    page = FakePage()
    main.main(page, start_view="login")

    assert len(callback_starts) == 1
    _click_forgot_password(page, "person@example.com")

    assert len(callback_starts) == 2
    assert supabase.reset_requests == [
        (
            "person@example.com",
            {"redirect_to": "http://127.0.0.1:8765/auth/recovery"},
        )
    ]


def test_forgot_password_sends_supabase_recovery_email_with_desktop_redirect(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    supabase = FakeSupabase()
    page = _prepare_recovery_page(monkeypatch, supabase)

    _click_forgot_password(page, "  Person@Example.com ")

    assert supabase.reset_requests == [
        (
            "person@example.com",
            {"redirect_to": "http://127.0.0.1:8765/auth/recovery"},
        )
    ]
    assert supabase.client_flow_types == ["implicit"]
    assert any(
        isinstance(control, ft.Text)
        and "If an account exists for that email" in (control.value or "")
        for control in _walk(page.controls[0])
    )


def test_forgot_password_rejects_non_email_identifier_without_auth_request(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    supabase = FakeSupabase()
    page = _prepare_recovery_page(monkeypatch, supabase)

    _click_forgot_password(page, "farmer_username")

    assert not supabase.reset_requests
    assert any(
        isinstance(control, ft.Text)
        and "Enter a valid email address" in (control.value or "")
        for control in _walk(page.controls[0])
    )


def test_forgot_password_failure_message_does_not_expose_auth_error(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    supabase = FakeSupabase()
    supabase.reset_error = RuntimeError("sensitive provider response")
    page = _prepare_recovery_page(monkeypatch, supabase)

    _click_forgot_password(page, "person@example.com")

    messages = [
        control.value
        for control in _walk(page.controls[0])
        if isinstance(control, ft.Text)
    ]
    assert "We couldn't send a reset email right now. Please try again later." in messages
    assert all("sensitive provider response" not in message for message in messages)
    assert "sensitive provider response" not in caplog.text
    assert "person@example.com" not in caplog.text
