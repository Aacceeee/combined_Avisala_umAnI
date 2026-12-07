"""Shared error handling helpers for the umAnI Admin, Buyer, and Farmer portals.

Provides consistent patterns for:
  * Logging errors to a file (reusing the logging setup from ``main.py``).
  * Showing friendly, user-facing messages without exposing tracebacks.
  * Handling database and network errors uniformly.
"""

from __future__ import annotations

import logging
from typing import Callable

import flet as ft

from supabase_functions.errors import FunctionsHttpError


logger = logging.getLogger(__name__)


def _log_exception(level: int, message: str, operation: str, error: Exception) -> None:
    """Log the original exception with traceback without exposing it to users."""
    logger.log(
        level,
        "%s during %s: %s",
        message,
        operation,
        type(error).__name__,
        exc_info=(type(error), error, error.__traceback__),
    )


# ---------------------------------------------------------------------------
# User-facing error display
# ---------------------------------------------------------------------------

def show_error(
    page: ft.Page,
    message: str,
    *,
    title: str = "Error",
    outcome: str = "failure",
) -> None:
    """Show a friendly error dialog to the user.

    Never exposes tracebacks or raw exception details to the user.
    """
    accent = "#8A1F1A" if outcome == "failure" else "#265304"
    page.show_dialog(
        ft.AlertDialog(
            modal=True,
            title=ft.Text(title, color="#043108", weight=ft.FontWeight.W_800),
            content=ft.Text(message, color="#31562C"),
            icon=ft.Container(
                alignment=ft.Alignment.CENTER,
                content=ft.Icon(
                    ft.Icons.ERROR_OUTLINE if outcome == "failure"
                    else ft.Icons.CHECK_CIRCLE_OUTLINE,
                    color=accent,
                    size=32,
                ),
            ),
            bgcolor="#D9D9D9",
            actions=[
                ft.TextButton(
                    "Okay",
                    on_click=lambda _event: page.pop_dialog(),
                    style=ft.ButtonStyle(color=accent),
                )
            ],
        )
    )


def show_snack_error(page: ft.Page, message: str) -> None:
    """Show a friendly SnackBar error message."""
    page.show_dialog(
        ft.SnackBar(
            content=ft.Text(message, color="#FFFFFF"),
            bgcolor="#265304",
            duration=3500,
        )
    )


# ---------------------------------------------------------------------------
# Database / network error handling
# ---------------------------------------------------------------------------

def handle_database_error(
    error: Exception,
    operation: str,
    *,
    page: ft.Page | None = None,
    user_message: str | None = None,
    title: str | None = None,
) -> str:
    """Log a database error and return a user-friendly message.

    If *page* is provided, also shows a friendly error dialog.
    """
    _log_exception(logging.ERROR, "Database error", operation, error)
    friendly = (
        user_message
        or f"{operation} failed. Please check your connection and try again."
    )
    if page is not None:
        show_error(page, friendly, title=title or f"{operation} failed")
    return friendly


def handle_network_error(
    error: Exception,
    operation: str,
    *,
    page: ft.Page | None = None,
    user_message: str | None = None,
) -> str:
    """Log a network error and return a user-friendly message.

    Handles ``FunctionsHttpError`` specially for HTTP status codes.
    """
    if isinstance(error, FunctionsHttpError):
        logger.warning(
            "Network error during %s: HTTP %s - %s",
            operation,
            error.status,
            error.message,
        )
        if error.status == 409:
            friendly = (
                user_message
                or "The information changed before this could complete. Please try again."
            )
        elif error.status == 403:
            friendly = (
                user_message or "You are not authorized to perform this action."
            )
        elif error.status == 404:
            friendly = (
                user_message or "The requested item was not found."
            )
        else:
            friendly = (
                user_message
                or f"{operation} failed due to a network error. Please try again."
            )
    else:
        _log_exception(logging.ERROR, "Network error", operation, error)
        friendly = (
            user_message
            or f"{operation} failed due to a network error. Please try again."
        )

    if page is not None:
        show_error(page, friendly, title=f"{operation} failed")
    return friendly


def handle_unexpected_error(
    error: Exception,
    operation: str,
    *,
    page: ft.Page | None = None,
    user_message: str | None = None,
) -> str:
    """Log an unexpected error with full traceback and show a safe user message.

    The traceback is logged to the file but never shown to the user.
    """
    _log_exception(logging.ERROR, "Unexpected error", operation, error)
    friendly = (
        user_message
        or "An unexpected error occurred. Please try again or contact support."
    )
    if page is not None:
        show_error(page, friendly, title="Something went wrong")
    return friendly


# ---------------------------------------------------------------------------
# Safe error wrapper for event handlers
# ---------------------------------------------------------------------------

def safe_handler(
    handler: Callable,
    *,
    operation: str,
    page: ft.Page | None = None,
    user_message: str | None = None,
) -> Callable:
    """Wrap an event handler so any exception is logged and surfaced safely.

    Use this for button click handlers and other UI callbacks that call
    external services or databases.
    """

    def wrapper(*args, **kwargs):
        try:
            return handler(*args, **kwargs)
        except FunctionsHttpError as error:
            return handle_network_error(
                error, operation, page=page, user_message=user_message
            )
        except Exception as error:  # noqa: BLE001 - we intentionally catch all
            return handle_unexpected_error(
                error, operation, page=page, user_message=user_message
            )

    return wrapper