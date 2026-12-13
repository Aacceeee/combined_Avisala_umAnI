from __future__ import annotations

import json
import logging
from collections.abc import Callable

import flet as ft
from supabase import Client

from data.auditor_portal.repository import AUDITOR_DATASETS, AuditorRepository


logger = logging.getLogger(__name__)


def main(
    page: ft.Page,
    *,
    supabase: Client,
    on_shared_logout: Callable[[], None],
) -> None:
    page.clean()
    page.title = "umAnI - Auditor"
    page.padding = 0
    page.bgcolor = "#080B06"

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
        dataset_buttons = [
            ft.TextButton(
                label,
                on_click=lambda _event, dataset=dataset: load_dataset(dataset),
            )
            for label, dataset in AUDITOR_DATASETS.items()
        ]
        controls: list[ft.Control] = [
            ft.Row(
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                controls=[
                    ft.Column(
                        spacing=4,
                        controls=[
                            ft.Text("Auditor", size=28, weight=ft.FontWeight.BOLD),
                            ft.Text(
                                "Read-only access to authorized umAnI records.",
                                color="#B5B8AE",
                            ),
                        ],
                    ),
                    ft.TextButton("Sign out", on_click=on_logout),
                ],
            ),
            ft.Row(wrap=True, controls=dataset_buttons),
            ft.Text(
                title,
                size=20,
                weight=ft.FontWeight.BOLD,
            ),
        ]

        if state["error"]:
            controls.append(ft.Text(state["error"], color="#FFB4AB"))
        elif not state["records"]:
            controls.append(ft.Text("No records are available."))
        else:
            controls.append(
                ft.Text(f"{len(state['records'])} record(s)", color="#B5B8AE")
            )
            controls.extend(
                ft.Container(
                    padding=12,
                    border=ft.Border.all(1, "#343A30"),
                    border_radius=8,
                    content=ft.Text(
                        json.dumps(
                            record,
                            default=str,
                            ensure_ascii=True,
                            sort_keys=True,
                        ),
                        selectable=True,
                    ),
                )
                for record in state["records"]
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
