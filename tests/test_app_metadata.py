from __future__ import annotations

from pathlib import Path
import sys
import tomllib

import pytest
import flet as ft

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "src" / "farmer_portal"))

from admin_portal import settings as admin_settings
from app_metadata import __version__
from buyer_portal import common as buyer_common
from buyer_portal import settings as buyer_settings
from farmer_portal import about_umani
from farmer_portal.about_umani import TEAM_MEMBERS, _about_content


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


def test_about_displays_the_shared_version_and_anonymized_team() -> None:
    texts = _text_values(_about_content(1.0))

    assert f"Version {__version__}" in texts
    assert all(member in texts for member in TEAM_MEMBERS)
    assert "Team member identities are anonymized for now." in texts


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
        assert "Team umAnI" in texts
