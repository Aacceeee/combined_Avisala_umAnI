from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

import flet as ft

from security.authentication import AuthenticationError, reauthenticate_current_user


logger = logging.getLogger(__name__)


def require_recent_authentication(
    page: ft.Page,
    supabase: Any,
    on_verified: Callable[[], None],
    on_failure: Callable[[str], None],
    *,
    purpose: str = "this sensitive action",
) -> None:
    password_field = ft.TextField(
        label="Current Admin password",
        password=True,
        can_reveal_password=False,
        autofocus=True,
    )

    def close_dialog(_event: ft.ControlEvent | None = None) -> None:
        password_field.value = ""
        page.pop_dialog()

    def verify_identity(_event: ft.ControlEvent) -> None:
        password = password_field.value or ""
        password_field.value = ""
        if not password:
            on_failure("Enter your current password to continue.")
            return

        page.pop_dialog()
        try:
            account = reauthenticate_current_user(supabase, password)
        except AuthenticationError:
            on_failure("Your identity could not be verified. Please try again.")
            return
        except Exception as error:
            logger.warning(
                "Sensitive-action re-authentication failed (%s).",
                type(error).__name__,
            )
            on_failure("Your identity could not be verified. Please try again.")
            return

        if account.role != "admin":
            on_failure("Please sign in again to continue.")
            return
        on_verified()

    page.show_dialog(
        ft.AlertDialog(
            modal=True,
            title=ft.Text("Confirm your Admin identity"),
            content=ft.Column(
                tight=True,
                spacing=12,
                controls=[
                    ft.Text(
                        f"Enter your current Admin password to authorize {purpose}."
                    ),
                    password_field,
                ],
            ),
            actions=[
                ft.TextButton("Cancel", on_click=close_dialog),
                ft.TextButton("Continue", on_click=verify_identity),
            ],
            actions_alignment=ft.MainAxisAlignment.END,
        )
    )
