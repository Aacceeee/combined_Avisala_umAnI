import pytest


@pytest.fixture(autouse=True)
def disable_contact_protection_for_isolated_tests(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("UMANI_CONTACT_PROTECTION_ENABLED", "false")
