import sys
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1] / "src" / "views" / "farmer_portal"),
)

import flet as ft
import pytest

from views.buyer_portal import common, dashboard, login, settings


def _walk(control):
    yield control
    content = getattr(control, "content", None)
    if content is not None:
        yield from _walk(content)
    for child in getattr(control, "controls", ()) or ():
        yield from _walk(child)


def _texts(control) -> set[str]:
    return {
        child.value
        for child in _walk(control)
        if isinstance(child, ft.Text) and isinstance(child.value, str)
    }


def _callback(_event) -> None:
    pass


class FakePage:
    def __init__(self, width: int, height: int) -> None:
        self.width = width
        self.height = height
        self.controls = []
        self.dialogs = []

    def add(self, *controls) -> None:
        self.controls.extend(controls)

    def update(self) -> None:
        pass

    def show_dialog(self, dialog) -> None:
        self.dialogs.append(dialog)


def test_desktop_settings_panel_fits_content_below_taller_header() -> None:
    width = 1366
    height = 697
    screen = settings.desktop_screen(
        width,
        height,
        on_dashboard=_callback,
        on_offers=_callback,
        on_profile=_callback,
        on_settings=_callback,
        on_logout=_callback,
        on_preview=lambda _label: _callback,
    )
    panel = screen.controls[1]
    scale = common.clamp(min(width / 1366, height / 900), 0.72, 1.12)
    expected_top = (20 + 102 + 18) * scale

    assert panel.top == pytest.approx(expected_top)
    assert panel.height == pytest.approx(570 * scale)
    assert panel.content.scroll == ft.ScrollMode.AUTO
    assert {
        "About umAnI",
        "Log-Out",
        "umAnI Version 1.0.0",
    }.issubset(_texts(panel))


@pytest.mark.parametrize("size", [(393, 852), (1366, 697)])
def test_language_and_notification_detail_panels_fit_their_content(
    size: tuple[int, int],
) -> None:
    width, height = size
    callback = _callback
    common_args = {
        "on_back": callback,
        "on_dashboard": callback,
        "on_offers": callback,
        "on_profile": callback,
        "on_settings": callback,
    }
    screens = (
        (
            settings.language_screen(
                width,
                height,
                language="English",
                on_select=lambda _language: callback,
                **common_args,
            ),
            350,
        ),
        (
            settings.notifications_screen(
                width,
                height,
                offer_updates=True,
                account_updates=True,
                on_offer_updates=callback,
                on_account_updates=callback,
                **common_args,
            ),
            360,
        ),
    )
    scale = (
        min(width / common.FRAME_WIDTH, height / common.FRAME_HEIGHT, common.MAX_SCALE)
        if width < common.MOBILE_BREAKPOINT
        else common.clamp(min(width / 1366, height / 900), 0.72, 1.12)
    )
    for screen, expected_height in screens:
        panel = next(
            control
            for control in _walk(screen)
            if isinstance(control, ft.Container)
            and control.blur is not None
            and control.height == pytest.approx(expected_height * scale)
        )
        assert panel.height < 560 * scale


def test_settings_version_label_centers_across_available_width() -> None:
    content = settings._content(1, _callback, lambda _label: _callback)
    version = next(
        control
        for control in _walk(content)
        if isinstance(control, ft.Text) and control.value == "umAnI Version 1.0.0"
    )

    assert content.horizontal_alignment == ft.CrossAxisAlignment.STRETCH
    assert version.text_align == ft.TextAlign.CENTER


def test_buyer_about_screen_matches_admin_about_content() -> None:
    content = settings._about_content(1, _callback)
    expected = {
        "Project Team",
        "Team umAnI",
        "umAnI Buyer Portal",
        "Version 1.0.0",
        "Smarter Choices for Every Palay Harvest.",
    }

    assert expected.issubset(_texts(content))
    assert content.scroll == ft.ScrollMode.AUTO
    assert not any("example.com" in value for value in _texts(content))


def test_about_umani_row_invokes_its_preview_callback() -> None:
    selected: list[str] = []

    def on_preview(label: str):
        return lambda _event: selected.append(label)

    content = settings._content(1, _callback, on_preview)
    about_row = next(
        control
        for control in _walk(content)
        if isinstance(control, ft.Container)
        and control.on_click is not None
        and "About umAnI" in _texts(control)
    )

    about_row.on_click(None)

    assert selected == ["About umAnI"]


@pytest.mark.parametrize("size", [(393, 852), (1366, 697)])
def test_about_settings_row_opens_about_screen_and_back_returns_to_settings(
    size: tuple[int, int],
) -> None:
    page = FakePage(*size)
    login.main(
        page,
        initial_view="settings",
        initial_buyer=dashboard.SAMPLE_BUYER,
    )
    root = page.controls[0]
    about_row = next(
        control
        for control in _walk(root)
        if isinstance(control, ft.Container)
        and control.on_click is not None
        and "About umAnI" in _texts(control)
    )

    about_row.on_click(None)

    assert {
        "umAnI Buyer Portal",
        "Version 1.0.0",
        "Project Team",
        "Team umAnI",
        "Smarter Choices for Every Palay Harvest.",
        "Back to Settings",
    }.issubset(_texts(root))

    back_button = next(
        control
        for control in _walk(root)
        if isinstance(control, ft.Container)
        and control.on_click is not None
        and "Back to Settings" in _texts(control)
    )
    back_button.on_click(None)

    assert "App Preferences" in _texts(root)


@pytest.mark.parametrize("size", [(393, 852), (1366, 697)])
def test_language_settings_row_opens_language_screen_and_selection_updates_settings(
    size: tuple[int, int],
) -> None:
    page = FakePage(*size)
    login.main(
        page,
        initial_view="settings",
        initial_buyer=dashboard.SAMPLE_BUYER,
    )
    root = page.controls[0]
    language_row = next(
        control
        for control in _walk(root)
        if isinstance(control, ft.Container)
        and control.on_click is not None
        and "Language" in _texts(control)
    )

    language_row.on_click(None)

    assert {
        "Choose your preferred language.",
        "English",
        "Filipino",
    }.issubset(_texts(root))

    filipino_option = next(
        control
        for control in _walk(root)
        if isinstance(control, ft.Container)
        and control.on_click is not None
        and _texts(control) == {"Filipino"}
    )
    filipino_option.on_click(None)

    back_button = next(
        control
        for control in _walk(root)
        if isinstance(control, ft.Container)
        and control.on_click is not None
        and "Back to Settings" in _texts(control)
    )
    back_button.on_click(None)

    assert {"Wika", "Mga Kagustuhan sa App", "Filipino"}.issubset(_texts(root))


@pytest.mark.parametrize("size", [(393, 852), (1366, 697)])
def test_help_and_support_row_opens_help_screen_and_back_returns_to_settings(
    size: tuple[int, int],
) -> None:
    page = FakePage(*size)
    login.main(
        page,
        initial_view="settings",
        initial_buyer=dashboard.SAMPLE_BUYER,
    )
    root = page.controls[0]
    help_row = next(
        control
        for control in _walk(root)
        if isinstance(control, ft.Container)
        and control.on_click is not None
        and "Help & Support" in _texts(control)
    )

    help_row.on_click(None)

    assert {
        "Help & Support",
        "Account verification",
        "Offers",
        "Profile",
        "Password",
        "Back to Settings",
    }.issubset(_texts(root))
    back_button = next(
        control
        for control in _walk(root)
        if isinstance(control, ft.Container)
        and control.on_click is not None
        and "Back to Settings" in _texts(control)
    )
    back_button.on_click(None)

    assert "App Preferences" in _texts(root)


@pytest.mark.parametrize("size", [(393, 852), (1366, 697)])
def test_notification_settings_row_opens_screen_and_retains_switches(
    size: tuple[int, int],
) -> None:
    page = FakePage(*size)
    login.main(
        page,
        initial_view="settings",
        initial_buyer=dashboard.SAMPLE_BUYER,
    )
    root = page.controls[0]

    def open_notifications() -> None:
        row = next(
            control
            for control in _walk(root)
            if isinstance(control, ft.Container)
            and control.on_click is not None
            and "Notifications" in _texts(control)
        )
        row.on_click(None)

    open_notifications()

    assert {
        "Notifications",
        "Offer updates",
        "Account updates",
        "Email and push delivery are not configured in this portal.",
    }.issubset(_texts(root))
    switches = [control for control in _walk(root) if isinstance(control, ft.Switch)]
    assert [switch.value for switch in switches] == [True, True]

    switches[0].on_change(SimpleNamespace(control=SimpleNamespace(value=False)))
    switches = [control for control in _walk(root) if isinstance(control, ft.Switch)]
    assert [switch.value for switch in switches] == [False, True]

    back_button = next(
        control
        for control in _walk(root)
        if isinstance(control, ft.Container)
        and control.on_click is not None
        and "Back to Settings" in _texts(control)
    )
    back_button.on_click(None)
    assert "App Preferences" in _texts(root)

    open_notifications()
    switches = [control for control in _walk(root) if isinstance(control, ft.Switch)]
    assert [switch.value for switch in switches] == [False, True]


@pytest.mark.parametrize("size", [(393, 852), (1366, 697)])
def test_change_password_is_unavailable_for_preview_accounts(
    size: tuple[int, int],
) -> None:
    page = FakePage(*size)
    buyer = replace(dashboard.SAMPLE_BUYER, account_identifier="buyer.test")
    login.main(page, initial_view="settings", initial_buyer=buyer)
    root = page.controls[0]

    password_row = next(
        control
        for control in _walk(root)
        if isinstance(control, ft.Container)
        and control.on_click is not None
        and "Change Password" in _texts(control)
    )
    password_row.on_click(None)
    password_fields = [
        control for control in _walk(root) if isinstance(control, ft.TextField)
    ]
    assert {
        "Current Password",
        "New Password",
        "Confirm New Password",
    }.issubset(_texts(root))
    assert [field.hint_text for field in password_fields] == [
        "Enter your current password",
        "Enter a new password",
        "Re-enter your new password",
    ]
    assert all(field.color == "#173D12" for field in password_fields)
    assert all(field.hint_style.color == "#888888" for field in password_fields)
    assert "Update Password" in _texts(root)

    def set_password(label: str, value: str) -> None:
        hint_by_label = {
            "Current Password": "Enter your current password",
            "New Password": "Enter a new password",
            "Confirm New Password": "Re-enter your new password",
        }
        field = next(
            control
            for control in _walk(root)
            if isinstance(control, ft.TextField)
            and control.hint_text == hint_by_label[label]
        )
        field.on_change(SimpleNamespace(control=SimpleNamespace(value=value)))

    def submit_password() -> None:
        button = next(
            control
            for control in _walk(root)
            if isinstance(control, ft.Container)
            and control.on_click is not None
            and "Update Password" in _texts(control)
        )
        button.on_click(None)

    set_password("Current Password", "Current-123")
    set_password("New Password", "New-Password-123")
    set_password("Confirm New Password", "New-Password-123")
    submit_password()
    assert "Update Password" in _texts(root)
    assert any(
        "Password changes are unavailable for preview accounts."
        in _texts(dialog)
        for dialog in page.dialogs
    )


def test_change_password_updates_authenticated_supabase_account() -> None:
    auth_user = SimpleNamespace(id="buyer-user-id", email="buyer@example.com")

    class FakeAuth:
        updated_password = ""

        def get_user(self):
            return SimpleNamespace(user=auth_user)

        def sign_in_with_password(self, credentials):
            assert credentials == {
                "email": auth_user.email,
                "password": "Current-123",
            }
            return SimpleNamespace(user=auth_user)

        def update_user(self, attributes):
            self.updated_password = attributes["password"]
            return SimpleNamespace(user=auth_user)

    supabase = SimpleNamespace(auth=FakeAuth())
    page = FakePage(1366, 697)
    buyer = replace(
        dashboard.SAMPLE_BUYER,
        account_identifier=auth_user.id,
        email=auth_user.email,
    )
    login.main(
        page,
        initial_view="settings",
        initial_buyer=buyer,
        supabase=supabase,
    )
    root = page.controls[0]
    password_row = next(
        control
        for control in _walk(root)
        if isinstance(control, ft.Container)
        and control.on_click is not None
        and "Change Password" in _texts(control)
    )
    password_row.on_click(None)

    values = {
        "Current Password": "Current-123",
        "New Password": "New-Password-123",
        "Confirm New Password": "New-Password-123",
    }
    for label, value in values.items():
        hint_by_label = {
            "Current Password": "Enter your current password",
            "New Password": "Enter a new password",
            "Confirm New Password": "Re-enter your new password",
        }
        field = next(
            control
            for control in _walk(root)
            if isinstance(control, ft.TextField)
            and control.hint_text == hint_by_label[label]
        )
        field.on_change(SimpleNamespace(control=SimpleNamespace(value=value)))
    submit_button = next(
        control
        for control in _walk(root)
        if isinstance(control, ft.Container)
        and control.on_click is not None
        and "Update Password" in _texts(control)
    )
    submit_button.on_click(None)

    assert supabase.auth.updated_password == "New-Password-123"
    assert "App Preferences" in _texts(root)
