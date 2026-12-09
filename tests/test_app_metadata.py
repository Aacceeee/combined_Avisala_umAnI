from __future__ import annotations

from pathlib import Path
import tomllib

from app_metadata import __version__
from farmer_portal.about_umani import TEAM_MEMBERS, _about_content


ROOT = Path(__file__).resolve().parents[1]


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
