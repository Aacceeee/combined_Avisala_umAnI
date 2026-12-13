from __future__ import annotations

import json
import logging
from collections.abc import Callable, Mapping

import flet as ft
from supabase import Client

from data.auditor_portal.repository import AUDITOR_DATASETS, AuditorRepository


logger = logging.getLogger(__name__)

PAGE_BACKGROUND = "#F5F7F2"
SURFACE = "#FFFFFF"
TEXT_PRIMARY = "#173D12"
TEXT_SECONDARY = "#5E6859"
ACCENT = "#245B15"
BORDER = "#DCE3D7"


def _format_value(value: object) -> str:
    if value is None:
        return "—"
    if isinstance(value, (dict, list)):
        return json.dumps(value, default=str, ensure_ascii=True, sort_keys=True)
    return str(value)


def _format_field_name(field: str) -> str:
    if field == "id":
        return "ID"
    if field.endswith("_id"):
        return f"{field[:-3].replace('_', ' ').title()} ID"
    if field.endswith("_kg"):
        return f"{field[:-3].replace('_', ' ').title()} (kg)"
    return field.replace("_", " ").title()


def _record_card(record: Mapping[str, object], index: int) -> ft.Container:
    primary_field = next(
        (
            field
            for field in ("crop", "name", "business_name", "event_type", "action")
            if record.get(field) not in (None, "")
        ),
        None,
    )
    heading = (
        f"{primary_field.replace('_', ' ').title()}: "
        f"{_format_value(record[primary_field])}"
        if primary_field
        else f"Record {index}"
    )
    priority_fields = (
        "created_at",
        "updated_at",
        "status",
        "quantity_kg",
        "top_buyer_name",
        "top_buyer_id",
        "farmer_id",
        "id",
    )
    ordered_fields = [field for field in priority_fields if field in record]
    ordered_fields.extend(
        sorted(field for field in record if field not in ordered_fields)
    )
    details = [
        ft.Row(
            spacing=16,
            vertical_alignment=ft.CrossAxisAlignment.START,
            controls=[
                ft.Container(
                    width=160,
                    content=ft.Text(
                        _format_field_name(field),
                        size=13,
                        color=TEXT_SECONDARY,
                        weight=ft.FontWeight.W_600,
                    ),
                ),
                ft.Text(
                    _format_value(record[field]),
                    size=13,
                    color=TEXT_PRIMARY,
                    selectable=True,
                    expand=True,
                ),
            ],
        )
        for field in ordered_fields
    ]
    return ft.Container(
        padding=18,
        bgcolor=SURFACE,
        border=ft.Border.all(1, BORDER),
        border_radius=14,
        content=ft.Column(
            spacing=12,
            controls=[
                ft.Text(
                    heading,
                    size=16,
                    color=TEXT_PRIMARY,
                    weight=ft.FontWeight.BOLD,
                ),
                ft.Divider(height=1, color=BORDER),
                *details,
            ],
        ),
    )


def main(
    page: ft.Page,
    *,
    supabase: Client,
    on_shared_logout: Callable[[], None],
) -> None:
    page.clean()
    page.title = "umAnI - Auditor"
    page.padding = 0
    page.theme_mode = ft.ThemeMode.LIGHT
    page.bgcolor = PAGE_BACKGROUND

    repository = AuditorRepository(supabase)
    state = {"dataset": "farmer_records", "records": [], "error": ""}
    root = ft.Container(expand=True, padding=24)

    def load_dataset(dataset_name: str) -> None:
        state["dataset"] = dataset_name
        state["error"] = ""
        try:
            state["records"] = repository.list_records(dataset_name)
        except Exception:
            logger.exception("Could not load Auditor dataset %s.", dataset_name)
            state["records"] = []
            state["error"] = "These records could not be loaded. Please try again."
        render()

    def on_logout(_event: ft.ControlEvent) -> None:
        on_shared_logout()

    def render() -> None:
        title = next(
            label
            for label, dataset in AUDITOR_DATASETS.items()
            if dataset == state["dataset"]
        )
        dataset_buttons = []
        for label, dataset in AUDITOR_DATASETS.items():
            selected = dataset == state["dataset"]
            dataset_buttons.append(
                ft.TextButton(
                    label,
                    on_click=lambda _event, dataset=dataset: load_dataset(dataset),
                    style=ft.ButtonStyle(
                        color="#FFFFFF" if selected else ACCENT,
                        bgcolor=ACCENT if selected else PAGE_BACKGROUND,
                        padding=ft.Padding.symmetric(horizontal=16, vertical=10),
                        shape=ft.RoundedRectangleBorder(radius=10),
                    ),
                )
            )
        controls: list[ft.Control] = [
            ft.Row(
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                controls=[
                    ft.Column(
                        spacing=4,
                        controls=[
                            ft.Text(
                                "Auditor",
                                size=28,
                                color=TEXT_PRIMARY,
                                weight=ft.FontWeight.BOLD,
                            ),
                            ft.Text(
                                "Read-only access to authorized umAnI records.",
                                color=TEXT_SECONDARY,
                            ),
                        ],
                    ),
                    ft.TextButton(
                        "Sign out",
                        on_click=on_logout,
                        style=ft.ButtonStyle(color=ACCENT),
                    ),
                ],
            ),
            ft.Row(wrap=True, spacing=8, run_spacing=8, controls=dataset_buttons),
            ft.Text(
                title,
                size=20,
                color=TEXT_PRIMARY,
                weight=ft.FontWeight.BOLD,
            ),
        ]

        if state["error"]:
            controls.append(
                ft.Container(
                    padding=14,
                    bgcolor="#FFF0EE",
                    border_radius=10,
                    content=ft.Text(state["error"], color="#8A1C13"),
                )
            )
        elif not state["records"]:
            controls.append(
                ft.Container(
                    padding=20,
                    bgcolor=SURFACE,
                    border=ft.Border.all(1, BORDER),
                    border_radius=14,
                    content=ft.Text(
                        "No records are available.",
                        color=TEXT_SECONDARY,
                    ),
                )
            )
        else:
            controls.extend(
                [
                    ft.Text(
                        f"{len(state['records'])} record(s)",
                        color=TEXT_SECONDARY,
                    ),
                    *(
                        _record_card(record, index)
                        for index, record in enumerate(state["records"], start=1)
                    ),
                ]
            )

        root.content = ft.Column(
            expand=True,
            spacing=16,
            scroll=ft.ScrollMode.AUTO,
            controls=controls,
        )
        page.update()

    page.add(root)
    load_dataset(state["dataset"])
