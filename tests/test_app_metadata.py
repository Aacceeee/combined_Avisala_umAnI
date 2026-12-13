from __future__ import annotations

from pathlib import Path
import sys
import tomllib

import pytest
import flet as ft

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "src" / "views" / "farmer_portal"))

from views.admin_portal import settings as admin_settings
from app_metadata import __version__
from views.buyer_portal import common as buyer_common
from views.buyer_portal import settings as buyer_settings
from views.farmer_portal import about_umani
from views.farmer_portal import app_settings as farmer_settings
from views.farmer_portal.about_umani import _about_content


def _text_values(control) -> set[str]:
    values: set[str] = set()
    value = getattr(control, "value", None)
    if isinstance(value, str):
        values.add(value)
    content = getattr(control, "content", None)
    if content is not None:
        values.update(_text_values(content))
    for child in getattr(control, "controls", ()) or ():
        values.update(_text_values(child))
    return values


def _walk_controls(control):
    yield control
    content = getattr(control, "content", None)
    if content is not None:
        yield from _walk_controls(content)
    for child in getattr(control, "controls", ()) or ():
        yield from _walk_controls(child)


def test_project_metadata_requires_supported_python_and_pins_flet() -> None:
    with (ROOT / "pyproject.toml").open("rb") as project_file:
        metadata = tomllib.load(project_file)
    project = metadata["project"]

    assert project["requires-python"] == ">=3.12"
    assert "version" in project["dynamic"]
    assert "flet==0.86.5" in project["dependencies"]
    assert (
        metadata["tool"]["setuptools"]["dynamic"]["version"]["attr"]
        == "app_metadata.__version__"
    )


def test_farmer_about_uses_the_admin_about_content_pattern() -> None:
    texts = _text_values(_about_content(1.0))

    assert {
        "umAnI Farmer Portal",
        f"Version {__version__}",
        "Project Team",
        "Team umAnI",
        "Smarter Choices for Every Palay Harvest.",
    }.issubset(texts)


def test_admin_about_remains_the_reference_about_layout() -> None:
    def callback(*_args: object) -> None:
        return None

    screen = admin_settings.about_screen(
        1280,
        800,
        on_back=callback,
        on_dashboard=callback,
        on_buyers=callback,
        on_offers=callback,
    )
    texts = _text_values(screen)

    assert {
        "umAnI Admin Portal",
        f"Version {__version__}",
        "Project Team",
        "Team umAnI",
        "Smarter Choices for Every Palay Harvest.",
    }.issubset(texts)


def test_farmer_desktop_settings_version_is_centered_in_panel() -> None:
    def callback(*_args: object) -> None:
        return None

    screen = farmer_settings.desktop_screen(
        1366,
        900,
        lambda _label: callback,
        callback,
    )
    panel = screen.controls[1]
    content = panel.content
    version_container = content.controls[-1]
    version_label = version_container.content
    scale = farmer_settings.assistant.clamp(
        min(1366 / 1366, 900 / 900),
        0.72,
        1.12,
    )

    assert content.width == pytest.approx(panel.width - 48 * scale)
    assert version_container.width == pytest.approx(content.width)
    assert version_container.alignment == ft.Alignment.CENTER
    assert version_label.text_align == ft.TextAlign.CENTER


def test_about_glass_panels_are_compact_in_mobile_and_desktop_layouts() -> None:
    def callback(*_args: object) -> None:
        return None

    mobile_width, mobile_height = 360, 800
    mobile_scale = min(
        mobile_width / buyer_common.FRAME_WIDTH,
        mobile_height / buyer_common.FRAME_HEIGHT,
        buyer_common.MAX_SCALE,
    )
    admin_mobile = admin_settings.about_screen(
        mobile_width,
        mobile_height,
        on_back=callback,
        on_dashboard=callback,
        on_buyers=callback,
        on_offers=callback,
    )
    buyer_mobile = buyer_settings.about_mobile_screen(
        mobile_scale,
        on_back=callback,
        on_dashboard=callback,
        on_offers=callback,
        on_profile=callback,
        on_settings=callback,
    )
    farmer_mobile = about_umani.mobile_screen(
        mobile_scale,
        on_back=callback,
        on_home=callback,
    )
    for screen, top in (
        (admin_mobile, 160),
        (buyer_mobile, 190),
        (farmer_mobile, 166),
    ):
        assert any(
            isinstance(control, ft.Container)
            and control.width == pytest.approx(363 * mobile_scale)
            and control.top == pytest.approx(top * mobile_scale)
            and control.height == pytest.approx(380 * mobile_scale)
            for control in _walk_controls(screen)
        )

    desktop_width, desktop_height = 1280, 800
    desktop_scale = buyer_common.clamp(
        min(desktop_width / 1366, desktop_height / 900),
        0.72,
        1.12,
    )
    buyer_desktop = buyer_settings.about_desktop_screen(
        desktop_width,
        desktop_height,
        on_back=callback,
        on_dashboard=callback,
        on_offers=callback,
        on_profile=callback,
        on_settings=callback,
    )
    farmer_desktop = about_umani.desktop_screen(
        desktop_width,
        desktop_height,
        on_back=callback,
        on_home=callback,
    )
    admin_desktop = admin_settings.about_screen(
        desktop_width,
        desktop_height,
        on_back=callback,
        on_dashboard=callback,
        on_buyers=callback,
        on_offers=callback,
    )
    expected_panel_width = min(
        desktop_width - 2 * max(30, min(desktop_width * 0.05, 84))
        - 40 * desktop_scale,
        760 * desktop_scale,
    )
    admin_panel = next(
        control
        for control in _walk_controls(admin_desktop)
        if isinstance(control, ft.Container)
        and control.width == pytest.approx(expected_panel_width)
        and control.top == pytest.approx(112 * desktop_scale)
    )
    for panel in (
        admin_panel,
        buyer_desktop.controls[1],
        farmer_desktop.controls[1],
    ):
        assert panel.width == pytest.approx(expected_panel_width)
        assert panel.top == pytest.approx(112 * desktop_scale)
        assert panel.height is None

    assert (
        buyer_settings._about_content(
            desktop_scale, lambda _event: None, desktop=True
        ).horizontal_alignment
        == ft.CrossAxisAlignment.STRETCH
    )
    assert (
        about_umani._about_content(desktop_scale, expand=False).horizontal_alignment
        == ft.CrossAxisAlignment.STRETCH
    )
    assert "Buyer Portal - Palay Purchasing" not in _text_values(buyer_desktop)


@pytest.mark.parametrize("size", [(360, 800), (1280, 800)])
def test_about_views_fit_target_phone_and_desktop_sizes(
    size: tuple[int, int],
) -> None:
    width, height = size

    def callback(*_args: object) -> None:
        return None

    admin = admin_settings.about_screen(
        width,
        height,
        on_back=callback,
        on_dashboard=callback,
        on_buyers=callback,
        on_offers=callback,
    )

    if width < buyer_common.MOBILE_BREAKPOINT:
        scale = min(
            width / buyer_common.FRAME_WIDTH,
            height / buyer_common.FRAME_HEIGHT,
            buyer_common.MAX_SCALE,
        )
        buyer = buyer_settings.about_mobile_screen(
            scale,
            on_back=callback,
            on_dashboard=callback,
            on_offers=callback,
            on_profile=callback,
            on_settings=callback,
        )
        farmer = about_umani.mobile_screen(
            scale,
            on_back=callback,
            on_home=callback,
        )
    else:
        buyer = buyer_settings.about_desktop_screen(
            width,
            height,
            on_back=callback,
            on_dashboard=callback,
            on_offers=callback,
            on_profile=callback,
            on_settings=callback,
        )
        farmer = about_umani.desktop_screen(
            width,
            height,
            on_back=callback,
            on_home=callback,
        )

    for screen, portal_name in (
        (admin, "umAnI Admin Portal"),
        (buyer, "umAnI Buyer Portal"),
        (farmer, "umAnI Farmer Portal"),
    ):
        sized_stacks = [
            control
            for control in _walk_controls(screen)
            if isinstance(control, ft.Stack)
            and control.width is not None
            and control.height is not None
        ]
        assert sized_stacks
        assert all(
            0 < control.width <= width and 0 < control.height <= height
            for control in sized_stacks
        )
        texts = _text_values(screen)
        assert portal_name in texts
        assert f"Version {__version__}" in texts
        assert "Project Team" in texts
        assert "Team umAnI" in texts
        assert "Smarter Choices for Every Palay Harvest." in texts
