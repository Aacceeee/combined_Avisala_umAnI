from __future__ import annotations

from collections.abc import Callable, Sequence
from decimal import Decimal
from dataclasses import replace
import logging
from math import isfinite
from pathlib import Path

import flet as ft
from services.farmer_portal import ahp
from . import ai_assistant as assistant
from . import app_settings
from . import buyer_contact
from . import buyer_details
from . import buyer_screen_common as screen_common
from data.farmer_portal import buyer_repository
from . import comparison_records
from services.farmer_portal.distance import haversine_km, validate_coordinates


MOBILE_BREAKPOINT = 720
DESKTOP_GRID_BREAKPOINT = 1100
PALAY_IMAGE = "harvest_details/palay_thumbnail.png"


def _with_buyer_distances(
    buyers: Sequence[buyer_details.Buyer],
    farmer_location,
) -> tuple[buyer_details.Buyer, ...]:
    try:
        farmer_coordinates = validate_coordinates(
            getattr(farmer_location, "latitude", None),
            getattr(farmer_location, "longitude", None),
        )
    except ValueError:
        farmer_coordinates = None

    measured_buyers = []
    for buyer in buyers:
        if buyer.is_sample:
            measured_buyers.append(buyer)
            continue

        distance_km = None
        if farmer_coordinates is not None and buyer.geocoding_status == "success":
            try:
                buyer_coordinates = validate_coordinates(
                    buyer.latitude,
                    buyer.longitude,
                )
                distance_km = haversine_km(
                    farmer_coordinates,
                    buyer_coordinates,
                )
            except ValueError:
                pass

        measured_buyers.append(
            replace(
                buyer,
                distance_km=distance_km,
                distance=(
                    f"{distance_km:.1f} km"
                    if distance_km is not None
                    else "Distance unavailable"
                ),
            )
        )
    return tuple(measured_buyers)


def _save_failure_message(error: Exception) -> str:
    cause = error.__cause__ or error
    if getattr(cause, "code", None) == "23503" and "farmer_profiles" in str(
        cause
    ):
        return (
            "Your farmer profile is missing from the database, so this "
            "comparison cannot be saved. Please contact support."
        )
    return "Comparison could not be saved. Check your connection and retry."


def _ahp_buyer_id(
    buyer: buyer_details.Buyer,
    index: int,
    used_ids: set[str],
) -> str:
    for candidate in (buyer.buyer_profile_id, buyer.offer_id):
        if (
            isinstance(candidate, str)
            and candidate.strip()
            and candidate not in used_ids
        ):
            used_ids.add(candidate)
            return candidate
    fallback_index = index + 1
    fallback = f"preview-{fallback_index}"
    while fallback in used_ids:
        fallback_index += 1
        fallback = f"preview-{fallback_index}"
    used_ids.add(fallback)
    return fallback


def _evaluate_ahp_comparison(
    buyers: Sequence[buyer_details.Buyer],
    criteria_judgments: ahp.Judgments | None,
    payment_method_judgments: ahp.Judgments | None,
) -> tuple[ahp.ComparisonResult | None, dict[str, buyer_details.Buyer]]:
    if criteria_judgments is None or payment_method_judgments is None:
        return None, {}

    offers: list[ahp.BuyerOffer] = []
    buyers_by_id: dict[str, buyer_details.Buyer] = {}
    used_ids: set[str] = set()
    for index, buyer in enumerate(buyers):
        buyer_id = _ahp_buyer_id(buyer, index, used_ids)
        buyers_by_id[buyer_id] = buyer
        offers.append(
            ahp.BuyerOffer(
                buyer_id=buyer_id,
                offered_price=buyer.price_per_kg,
                distance=buyer.distance_km,
                payment_method=buyer.payment,
            )
        )
    result = ahp.rank_buyers(
        offers,
        criteria_judgments,
        payment_method_judgments,
    )
    return result, buyers_by_id


def _comparison_location_text(farmer_location) -> str | None:
    location_text = getattr(farmer_location, "location_text", None)
    if isinstance(location_text, str) and location_text.strip():
        return location_text.strip()

    latitude = getattr(farmer_location, "latitude", None)
    longitude = getattr(farmer_location, "longitude", None)
    try:
        latitude_value = float(latitude)
        longitude_value = float(longitude)
    except (TypeError, ValueError):
        return None
    if not isfinite(latitude_value) or not isfinite(longitude_value):
        return None
    return f"{latitude_value:.6f}, {longitude_value:.6f}"


def _comparison_buyer_records(
    comparison_result: ahp.ComparisonResult,
    buyers_by_id: dict[str, buyer_details.Buyer],
) -> tuple[comparison_records.ComparisonBuyerRecord, ...]:
    records = []
    for evaluation in comparison_result.buyers:
        buyer = buyers_by_id[evaluation.buyer_id]
        if (
            buyer.is_sample
            or not buyer.buyer_profile_id
            or not buyer.offer_id
        ):
            raise ValueError("A ranked buyer is missing its saved profile or offer.")
        price_per_kg = buyer.price_per_kg
        records.append(
            comparison_records.ComparisonBuyerRecord(
                buyer_id=buyer.buyer_profile_id,
                offer_id=buyer.offer_id,
                name=buyer.name,
                location=buyer.location,
                distance_km=buyer.distance_km,
                price_per_kg=(
                    str(price_per_kg)
                    if price_per_kg is not None
                    else None
                ),
                price=buyer.price,
                payment=buyer.payment,
                accepted_quantity=buyer.accepted_quantity,
                payment_description=buyer.payment_description,
                description=buyer.description,
                status=buyer.status,
                last_confirmed=buyer.last_confirmed,
                phone_number=buyer.phone_number,
                business_type=buyer.business_type,
                requirements=buyer.requirements,
                rank=evaluation.rank,
                score=evaluation.overall_score,
            )
        )
    return tuple(records)


def _tied_ranks(result: ahp.ComparisonResult | None) -> set[int]:
    if result is None or result.status != "ranked":
        return set()
    counts: dict[int, int] = {}
    for evaluation in result.buyers:
        if evaluation.rank is not None:
            counts[evaluation.rank] = counts.get(evaluation.rank, 0) + 1
    return {rank for rank, count in counts.items() if count > 1}


def _format_issue_line(
    issue: ahp.DataIssue,
    buyers_by_id: dict[str, buyer_details.Buyer],
) -> str:
    if issue.buyer_id is not None:
        buyer = buyers_by_id.get(issue.buyer_id)
        buyer_label = buyer.name if buyer is not None and buyer.name else issue.buyer_id
        return f"• {buyer_label} ({issue.field}): {issue.message}"
    return f"• {issue.field}: {issue.message}"


def _sample_badge(scale: float) -> ft.Container:
    return ft.Container(
        bgcolor="#E7EFDF",
        border_radius=14 * scale,
        padding=ft.Padding.symmetric(
            horizontal=8 * scale,
            vertical=4 * scale,
        ),
        content=ft.Text(
            "SAMPLE RESULTS",
            size=9 * scale,
            color="#265304",
            font_family="Inter",
            weight=ft.FontWeight.W_800,
            no_wrap=True,
        ),
    )


def _rank_badge(
    scale: float,
    rank: int | None,
    *,
    size: float = 30,
    sample_data: bool = True,
    ahp_ranked: bool = False,
    unranked_neutral: bool = False,
) -> ft.Container:
    colors = ("#FFC900", "#77776D", "#A45614")
    show_number = (sample_data or ahp_ranked) and not unranked_neutral and rank is not None
    if show_number:
        bgcolor = colors[rank - 1] if rank <= len(colors) else "#A2E66C"
    elif unranked_neutral:
        bgcolor = "#E7EFDF"
    else:
        bgcolor = "#A2E66C"
    return ft.Container(
        width=size * scale,
        height=size * scale,
        bgcolor=bgcolor,
        border_radius=size * scale / 2,
        alignment=ft.Alignment.CENTER,
        shadow=assistant.shadow(scale, blur=4, offset_y=3),
        content=(
            ft.Text(
                str(rank),
                size=15 * scale,
                color="#173C15" if rank == 1 or rank > len(colors) else "#FFFFFF",
                font_family="Inter",
                weight=ft.FontWeight.W_800,
            )
            if show_number
            else ft.Icon(
                ft.Icons.INFO_OUTLINE if unranked_neutral else ft.Icons.CHECK,
                size=18 * scale,
                color="#265304",
            )
        ),
    )


def _detail_button(
    scale: float,
    *,
    on_click: Callable[[ft.ControlEvent], None],
    desktop: bool,
    width: float,
) -> ft.Container:
    return ft.Container(
        width=width,
        height=(44 if desktop else 54) * scale,
        bgcolor="#A7C6A0",
        border_radius=24 * scale,
        alignment=ft.Alignment.CENTER,
        shadow=assistant.shadow(scale, blur=4, offset_y=3),
        on_click=on_click,
        content=ft.Row(
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=3 * scale,
            controls=[
                ft.Text(
                    "View Details" if desktop else "View Full\nDetails",
                    size=(12 if desktop else 9) * scale,
                    color="#043108",
                    font_family="Inter",
                    weight=ft.FontWeight.W_800,
                    text_align=ft.TextAlign.CENTER,
                    max_lines=2,
                    expand=True,
                ),
                ft.Icon(
                    ft.Icons.CHEVRON_RIGHT,
                    size=16 * scale,
                    color="#265304",
                ),
            ],
        ),
    )


def _buyer_row(
    scale: float,
    buyer: buyer_details.Buyer,
    rank: int | None,
    *,
    width: float,
    on_details: Callable[[ft.ControlEvent], None],
    desktop: bool = False,
    sample_data: bool = True,
    evaluation: ahp.BuyerEvaluation | None = None,
    tied: bool = False,
    ahp_status: ahp.ComparisonStatus | None = None,
) -> ft.Container:
    ahp_ranked = ahp_status == "ranked" and evaluation is not None and evaluation.rank is not None
    unranked_neutral = ahp_status in ("incomplete", "single_buyer")
    display_rank = evaluation.rank if ahp_ranked else rank
    image_size = (82 if desktop else 58) * scale
    row_height = (102 if desktop else 82) * scale
    return ft.Container(
        width=width,
        height=row_height,
        bgcolor="#D9D9D9",
        border_radius=28 * scale,
        padding=(12 if desktop else 10) * scale,
        shadow=assistant.shadow(scale, blur=6, offset_y=4),
        content=ft.Row(
            spacing=(10 if desktop else 8) * scale,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                _rank_badge(
                    scale,
                    display_rank,
                    size=34 if desktop else 30,
                    sample_data=sample_data,
                    ahp_ranked=ahp_ranked,
                    unranked_neutral=unranked_neutral,
                ),
                ft.Image(
                    src=PALAY_IMAGE,
                    width=image_size,
                    height=image_size,
                    fit=ft.BoxFit.COVER,
                    border_radius=17 * scale,
                ),
                ft.Column(
                    expand=True,
                    spacing=3 * scale,
                    controls=[
                        ft.Text(
                            buyer.name,
                            size=(17 if desktop else 14) * scale,
                            color="#043108",
                            font_family="Inter",
                            weight=ft.FontWeight.W_800,
                            no_wrap=True,
                            overflow=ft.TextOverflow.ELLIPSIS,
                        ),
                        ft.Row(
                            spacing=4 * scale,
                            controls=[
                                ft.Icon(
                                    ft.Icons.LOCATION_ON,
                                    size=(16 if desktop else 14) * scale,
                                    color="#347500",
                                ),
                                ft.Text(
                                    (
                                        f"{buyer.location} · {buyer.distance}"
                                        if buyer.distance
                                        else buyer.location
                                    ),
                                    expand=True,
                                    size=(13 if desktop else 10) * scale,
                                    color="#31562C",
                                    font_family="Inter",
                                    max_lines=2,
                                    overflow=ft.TextOverflow.ELLIPSIS,
                                ),
                            ],
                        ),
                        ft.Row(
                            spacing=4 * scale,
                            controls=[
                                ft.Icon(
                                    ft.Icons.PAYMENT,
                                    size=(15 if desktop else 13) * scale,
                                    color="#347500",
                                ),
                                ft.Text(
                                    buyer.payment,
                                    expand=True,
                                    size=(12 if desktop else 10) * scale,
                                    color="#31562C",
                                    font_family="Inter",
                                    no_wrap=True,
                                    overflow=ft.TextOverflow.ELLIPSIS,
                                ),
                            ],
                        ),
                    ],
                ),
                _detail_button(
                    scale,
                    on_click=on_details,
                    desktop=desktop,
                    width=(78 if desktop else 60) * scale,
                ),
            ],
        ),
    )


def _buyer_desktop_card(
    scale: float,
    buyer: buyer_details.Buyer,
    rank: int | None,
    *,
    width: float,
    on_details: Callable[[ft.ControlEvent], None],
    sample_data: bool = True,
    evaluation: ahp.BuyerEvaluation | None = None,
    tied: bool = False,
    ahp_status: ahp.ComparisonStatus | None = None,
) -> ft.Container:
    ahp_ranked = ahp_status == "ranked" and evaluation is not None and evaluation.rank is not None
    unranked_neutral = ahp_status in ("incomplete", "single_buyer")
    display_rank = evaluation.rank if ahp_ranked else rank
    if ahp_ranked and display_rank is not None:
        header_label = (
            f"RANK {display_rank} (TIED)"
            if tied
            else ("TOP MATCH" if display_rank == 1 else f"RANK {display_rank}")
        )
    elif ahp_status == "single_buyer":
        header_label = "SINGLE BUYER"
    elif ahp_status == "incomplete":
        header_label = "INCOMPLETE"
    elif sample_data and display_rank is not None:
        header_label = "TOP MATCH" if display_rank == 1 else f"RANK {display_rank}"
    else:
        header_label = "VERIFIED OFFER"

    return ft.Container(
        width=width,
        height=344 * scale,
        bgcolor="#D9D9D9",
        border_radius=30 * scale,
        padding=16 * scale,
        shadow=assistant.shadow(scale, blur=7, offset_y=4),
        content=ft.Column(
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=11 * scale,
            controls=[
                ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    controls=[
                        _rank_badge(
                            scale,
                            display_rank,
                            sample_data=sample_data,
                            ahp_ranked=ahp_ranked,
                            unranked_neutral=unranked_neutral,
                        ),
                        ft.Text(
                            header_label,
                            size=10 * scale,
                            color="#31562C",
                            font_family="Inter",
                            weight=ft.FontWeight.W_800,
                        ),
                    ],
                ),
                ft.Image(
                    src=PALAY_IMAGE,
                    width=92 * scale,
                    height=92 * scale,
                    fit=ft.BoxFit.COVER,
                    border_radius=22 * scale,
                ),
                ft.Text(
                    buyer.name,
                    size=19 * scale,
                    color="#043108",
                    font_family="Inter",
                    weight=ft.FontWeight.W_800,
                    no_wrap=True,
                ),
                ft.Row(
                    alignment=ft.MainAxisAlignment.CENTER,
                    spacing=5 * scale,
                    controls=[
                        ft.Icon(
                            ft.Icons.LOCATION_ON,
                            size=17 * scale,
                            color="#347500",
                        ),
                        ft.Text(
                            (
                                f"{buyer.location} · {buyer.distance}"
                                if buyer.distance
                                else buyer.location
                            ),
                            size=12 * scale,
                            color="#31562C",
                            font_family="Inter",
                            text_align=ft.TextAlign.CENTER,
                            max_lines=2,
                        ),
                    ],
                ),
                ft.Row(
                    alignment=ft.MainAxisAlignment.CENTER,
                    spacing=6 * scale,
                    controls=[
                        ft.Icon(
                            ft.Icons.PAYMENT,
                            size=17 * scale,
                            color="#347500",
                        ),
                        ft.Text(
                            buyer.payment,
                            size=12 * scale,
                            color="#31562C",
                            font_family="Inter",
                            text_align=ft.TextAlign.CENTER,
                            max_lines=1,
                            overflow=ft.TextOverflow.ELLIPSIS,
                        ),
                    ],
                ),
                _detail_button(
                    scale,
                    on_click=on_details,
                    desktop=True,
                    width=width - 48 * scale,
                ),
            ],
        ),
    )


def _results_heading(
    scale: float,
    *,
    sample_data: bool = True,
    ahp_status: ahp.ComparisonStatus | None = None,
) -> ft.Column:
    if ahp_status == "ranked":
        title = "Here are your top buyers!"
        subtitle = "Ranked via AHP from your confirmed preferences."
    elif ahp_status == "single_buyer":
        title = "Single eligible buyer found"
        subtitle = "At least two eligible buyers are required for comparative ranking."
    elif ahp_status == "incomplete":
        title = "Comparison incomplete"
        subtitle = "Required buyer data or consistency checks prevented definitive ranking."
    elif sample_data:
        title = "Here are your top buyers!"
        subtitle = "Ranked against your confirmed preferences."
    else:
        title = "Current verified buyer offers"
        subtitle = "From verified, active buyers."
    return ft.Column(
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        spacing=4 * scale,
        controls=[
            ft.Icon(
                ft.Icons.EMOJI_EVENTS,
                size=42 * scale,
                color="#F5A000",
                shadows=[assistant.shadow(scale, blur=5, offset_y=4)],
            ),
            ft.Text(
                title,
                size=22 * scale,
                color="#FFFFFF",
                font_family="Inter",
                weight=ft.FontWeight.W_800,
                text_align=ft.TextAlign.CENTER,
            ),
            ft.Text(
                subtitle,
                size=13 * scale,
                color="#FFFFFF",
                font_family="Inter",
                text_align=ft.TextAlign.CENTER,
                max_lines=2,
            ),
            *([_sample_badge(scale)] if sample_data and ahp_status is None else []),
        ],
    )


def _empty_results(scale: float, message: str) -> ft.Container:
    return ft.Container(
        width=320 * scale,
        padding=18 * scale,
        border_radius=20 * scale,
        bgcolor="#D9D9D9",
        alignment=ft.Alignment.CENTER,
        content=ft.Text(
            message,
            size=14 * scale,
            color="#31562C",
            font_family="Inter",
            text_align=ft.TextAlign.CENTER,
        ),
    )


def _comparison_action_button(
    scale: float,
    label: str,
    icon: ft.IconData,
    on_click: Callable[[ft.ControlEvent], None] | None,
    *,
    width: float,
    enabled: bool = True,
) -> ft.Container:
    return ft.Container(
        width=width,
        height=50 * scale,
        bgcolor="#265304" if enabled else "#62765B",
        border=ft.Border.all(scale, "#FFFFFF"),
        border_radius=28 * scale,
        alignment=ft.Alignment.CENTER,
        shadow=assistant.shadow(scale, blur=8, offset_y=4),
        on_click=on_click if enabled else None,
        content=ft.Row(
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=6 * scale,
            controls=[
                ft.Icon(
                    icon,
                    size=19 * scale,
                    color="#FFFFFF",
                ),
                ft.Text(
                    label,
                    size=12 * scale,
                    color="#FFFFFF",
                    font_family="Inter",
                    weight=ft.FontWeight.W_700,
                    no_wrap=True,
                ),
            ],
        ),
    )


def mobile_screen(
    scale: float,
    on_details: Callable[[buyer_details.Buyer], Callable[[ft.ControlEvent], None]],
    on_back: Callable[[ft.ControlEvent], None],
    on_new_comparison: Callable[[ft.ControlEvent], None],
    on_settings: Callable[[ft.ControlEvent], None] | None = None,
    on_home: Callable[[ft.ControlEvent], None] | None = None,
    buyers: Sequence[buyer_details.Buyer] | None = None,
    *,
    sample_data: bool = True,
    empty_message: str = "No eligible buyers are available.",
    comparison_result: ahp.ComparisonResult | None = None,
    buyers_by_id: dict[str, buyer_details.Buyer] | None = None,
    save_label: str = "Sign in to Save",
    save_enabled: bool = False,
    on_save_comparison: Callable[[ft.ControlEvent], None] | None = None,
) -> ft.Stack:
    ahp_status = comparison_result.status if comparison_result is not None else None
    tied = _tied_ranks(comparison_result)
    buyer_lookup = buyers_by_id or {}
    if comparison_result is not None:
        ordered_pairs: list[tuple[buyer_details.Buyer, ahp.BuyerEvaluation | None]] = [
            (buyer_lookup[evaluation.buyer_id], evaluation)
            for evaluation in comparison_result.buyers
            if evaluation.buyer_id in buyer_lookup
        ]
    else:
        eligible_buyers = tuple(
            buyer
            for buyer in (buyer_details.BUYERS if buyers is None else buyers)
            if buyer.verified
        )
        ordered_pairs = [(buyer, None) for buyer in eligible_buyers]

    buyer_cards = (
        [
            _buyer_row(
                scale,
                buyer,
                index if comparison_result is None else None,
                width=333 * scale,
                on_details=on_details(buyer),
                sample_data=sample_data,
                evaluation=evaluation,
                tied=(
                    evaluation is not None
                    and evaluation.rank is not None
                    and evaluation.rank in tied
                ),
                ahp_status=ahp_status,
            )
            for index, (buyer, evaluation) in enumerate(ordered_pairs, start=1)
        ]
        if ordered_pairs
        else [_empty_results(scale, empty_message)]
    )

    # Calculate content height for the scrollable area (heading + buyer cards)
    # The panel will adapt to content but be constrained by available screen space
    max_panel_height = 540 * scale
    content_height = (190 + 100 * max(len(ordered_pairs), 1)) * scale
    panel_height = min(max_panel_height, content_height)

    return ft.Stack(
        width=screen_common.FRAME_WIDTH * scale,
        height=screen_common.FRAME_HEIGHT * scale,
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
        controls=[
            ft.Container(
                left=12 * scale,
                top=62 * scale,
                width=42 * scale,
                height=36 * scale,
                on_click=on_back,
                content=ft.Image(
                    src=assistant.BACK_ASSET,
                    fit=ft.BoxFit.CONTAIN,
                ),
            ),
            *assistant.mobile_brand(scale),
            ft.Container(
                left=15 * scale,
                top=194 * scale,
                width=363 * scale,
                height=panel_height,
                bgcolor="#4D0A0C07",
                border=ft.Border.all(scale, "#1CFFFFFF"),
                border_radius=40 * scale,
                blur=ft.Blur(12.5 * scale, 12.5 * scale),
                shadow=assistant.shadow(scale),
                padding=13 * scale,
                content=ft.Column(
                    expand=True,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    spacing=8 * scale,
                    scroll=ft.ScrollMode.AUTO,
                    controls=[
                        _results_heading(
                            scale,
                            sample_data=sample_data,
                            ahp_status=ahp_status,
                        ),
                        *buyer_cards,
                    ],
                ),
            ),
            ft.Container(
                left=15 * scale,
                top=194 * scale + panel_height + 8 * scale,
                width=363 * scale,
                content=ft.Row(
                    spacing=8 * scale,
                    controls=[
                        _comparison_action_button(
                            scale,
                            save_label,
                            ft.Icons.CHECK if save_label == "Saved to History" else ft.Icons.SAVE,
                            on_save_comparison,
                            width=177.5 * scale,
                            enabled=save_enabled,
                        ),
                        _comparison_action_button(
                            scale,
                            "New Comparison",
                            ft.Icons.AUTORENEW,
                            on_new_comparison,
                            width=177.5 * scale,
                        ),
                    ],
                ),
            ),
            ft.Container(
                left=31.5 * scale,
                top=774 * scale,
                content=assistant.bottom_navigation(
                    scale,
                    active="Home",
                    on_home=on_home,
                    on_settings=on_settings,
                ),
            ),
        ],
    )


def desktop_screen(
    width: float,
    height: float,
    on_details: Callable[[buyer_details.Buyer], Callable[[ft.ControlEvent], None]],
    on_back: Callable[[ft.ControlEvent], None],
    on_new_comparison: Callable[[ft.ControlEvent], None],
    on_settings: Callable[[ft.ControlEvent], None] | None = None,
    on_home: Callable[[ft.ControlEvent], None] | None = None,
    buyers: Sequence[buyer_details.Buyer] | None = None,
    *,
    sample_data: bool = True,
    empty_message: str = "No eligible buyers are available.",
    comparison_result: ahp.ComparisonResult | None = None,
    buyers_by_id: dict[str, buyer_details.Buyer] | None = None,
    save_label: str = "Sign in to Save",
    save_enabled: bool = False,
    on_save_comparison: Callable[[ft.ControlEvent], None] | None = None,
) -> ft.Stack:
    ahp_status = comparison_result.status if comparison_result is not None else None
    tied = _tied_ranks(comparison_result)
    buyer_lookup = buyers_by_id or {}
    if comparison_result is not None:
        ordered_pairs: list[tuple[buyer_details.Buyer, ahp.BuyerEvaluation | None]] = [
            (buyer_lookup[evaluation.buyer_id], evaluation)
            for evaluation in comparison_result.buyers
            if evaluation.buyer_id in buyer_lookup
        ]
    else:
        eligible_buyers = tuple(
            buyer
            for buyer in (buyer_details.BUYERS if buyers is None else buyers)
            if buyer.verified
        )
        ordered_pairs = [(buyer, None) for buyer in eligible_buyers]

    landscape = width > height
    scale = assistant.clamp(
        min(width / 1366, height / 900),
        0.45 if landscape else 0.72,
        1.12,
    )
    side_margin = assistant.clamp(width * 0.05, 28, 84)
    content_width = width - 2 * side_margin
    header = assistant.desktop_header(
        scale,
        on_back,
        on_home=on_home,
        on_settings=on_settings,
        width=width,
    )
    header_height = (138 if width < 1000 else 78) * scale
    panel_top_min = 20 * scale + header_height + 20 * scale
    panel_width = min(
        content_width,
        max(1200 * scale, width * 0.9) if landscape else 1200 * scale,
    )
    heading_height = 110 + (
        28 if sample_data and ahp_status is None else 0
    )
    if width >= DESKTOP_GRID_BREAKPOINT:
        num_buyers = len(ordered_pairs)
        num_rows = max(1, (num_buyers + 2) // 3)
        results_height = 344 * num_rows + 14 * (num_rows - 1)
    else:
        results_height = 102 * len(ordered_pairs) + 9 * max(
            len(ordered_pairs) - 1,
            0,
        )
    if not ordered_pairs:
        results_height = 72
    content_height = (
        56 + heading_height + 12 + results_height
    ) * scale
    action_group_height = 62 * scale
    available_panel_height = max(
        120 * scale,
        height - panel_top_min - 16 * scale - action_group_height,
    )
    panel_height = min(680 * scale, content_height, available_panel_height)
    results_group_height = panel_height + action_group_height
    panel_top = max((height - results_group_height) / 2, panel_top_min)
    panel_top = min(
        panel_top,
        max(
            panel_top_min,
            height - results_group_height - 16 * scale,
        ),
    )
    inner_width = panel_width - 56 * scale
    if not ordered_pairs:
        results: ft.Control = _empty_results(scale, empty_message)
    elif width >= DESKTOP_GRID_BREAKPOINT:
        card_width = (inner_width - 28 * scale) / 3
        # Create a grid with multiple rows (3 columns per row)
        grid_rows = []
        for row_start in range(0, len(ordered_pairs), 3):
            row_cards = ordered_pairs[row_start:row_start + 3]
            grid_rows.append(
                ft.Row(
                    alignment=ft.MainAxisAlignment.CENTER,
                    spacing=14 * scale,
                    controls=[
                        _buyer_desktop_card(
                            scale,
                            buyer,
                            index if comparison_result is None else None,
                            width=card_width,
                            on_details=on_details(buyer),
                            sample_data=sample_data,
                            evaluation=evaluation,
                            tied=(
                                evaluation is not None
                                and evaluation.rank is not None
                                and evaluation.rank in tied
                            ),
                            ahp_status=ahp_status,
                        )
                        for index, (buyer, evaluation) in enumerate(row_cards, start=row_start + 1)
                    ],
                )
            )
        results = ft.Column(
            spacing=14 * scale,
            controls=grid_rows,
        )
    else:
        results = ft.Column(
            spacing=9 * scale,
            controls=[
                _buyer_row(
                    scale,
                    buyer,
                    index if comparison_result is None else None,
                    width=inner_width,
                    on_details=on_details(buyer),
                    sample_data=sample_data,
                    desktop=True,
                    evaluation=evaluation,
                    tied=(
                        evaluation is not None
                        and evaluation.rank is not None
                        and evaluation.rank in tied
                    ),
                    ahp_status=ahp_status,
                )
                for index, (buyer, evaluation) in enumerate(ordered_pairs, start=1)
            ],
        )
    return ft.Stack(
        width=width,
        height=height,
        clip_behavior=ft.ClipBehavior.NONE,
        controls=[
            ft.Container(
                left=side_margin,
                top=20 * scale,
                width=content_width,
                content=header,
            ),
            ft.Container(
                left=(width - panel_width) / 2,
                top=panel_top,
                width=panel_width,
                height=panel_height,
                bgcolor="#4D0A0C07",
                border=ft.Border.all(
                    scale,
                    ft.Colors.with_opacity(0.14, "#FFFFFF"),
                ),
                border_radius=40 * scale,
                blur=ft.Blur(18 * scale, 18 * scale),
                clip_behavior=ft.ClipBehavior.HARD_EDGE,
                shadow=assistant.shadow(scale, blur=18, offset_y=8),
                padding=ft.Padding.symmetric(horizontal=28 * scale, vertical=28 * scale),
                content=ft.Column(
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    spacing=12 * scale,
                    scroll=ft.ScrollMode.AUTO,
                    controls=[
                        _results_heading(
                            scale,
                            sample_data=sample_data,
                            ahp_status=ahp_status,
                        ),
                        results,
                    ],
                ),
            ),
            ft.Container(
                left=(width - panel_width) / 2,
                top=panel_top + panel_height + 12 * scale,
                width=panel_width,
                padding=ft.Padding.symmetric(horizontal=28 * scale),
                content=ft.Row(
                    spacing=12 * scale,
                    controls=[
                        _comparison_action_button(
                            scale,
                            save_label,
                            ft.Icons.CHECK if save_label == "Saved to History" else ft.Icons.SAVE,
                            on_save_comparison,
                            width=(panel_width - 68 * scale) / 2,
                            enabled=save_enabled,
                        ),
                        _comparison_action_button(
                            scale,
                            "New Comparison",
                            ft.Icons.AUTORENEW,
                            on_new_comparison,
                            width=(panel_width - 68 * scale) / 2,
                        ),
                    ],
                ),
            ),
        ],
    )


def main(
    page: ft.Page,
    *,
    eligible_buyers: Sequence[buyer_details.Buyer] | None = None,
    on_back_callback=None,
    supabase=None,
    farmer_location=None,
    harvest_quantity_kg: Decimal | int | float | str | None = None,
    preference_message: str | None = None,
    criteria_judgments: ahp.Judgments | None = None,
    payment_method_judgments: ahp.Judgments | None = None,
    on_start_new_comparison=None,
) -> None:
    del preference_message
    screen_common.configure_page(page)
    sample_data = supabase is None and eligible_buyers is None
    load_error = None
    if supabase is not None:
        try:
            available_buyers = (
                buyer_repository.SupabaseFarmerBuyerRepository(
                    supabase
                ).list_eligible_buyers(harvest_quantity_kg)
            )
        except buyer_repository.InvalidHarvestQuantityError:
            available_buyers = ()
            load_error = (
                "Harvest quantity is missing or invalid. Please restart "
                "the comparison."
            )
        except buyer_repository.FarmerBuyerRepositoryError:
            available_buyers = ()
            load_error = (
                "Buyer offers could not be loaded. Please try again later."
            )
    else:
        available_buyers = tuple(
            buyer_details.BUYERS if eligible_buyers is None else eligible_buyers
        )
    available_buyers = tuple(buyer for buyer in available_buyers if buyer.verified)
    available_buyers = _with_buyer_distances(
        available_buyers,
        farmer_location,
    )
    comparison_result = None
    buyers_by_id: dict[str, buyer_details.Buyer] = {}
    if load_error is None:
        comparison_result, buyers_by_id = _evaluate_ahp_comparison(
            available_buyers,
            criteria_judgments,
            payment_method_judgments,
        )
    save_eligible = (
        comparison_result is not None
        and comparison_result.status in ("ranked", "single_buyer", "incomplete")
        and bool(comparison_result.buyers)
    )
    empty_message = load_error or (
        "No verified offers from active buyers are available right now."
    )
    initial_buyer = (
        buyers_by_id[comparison_result.buyers[0].buyer_id]
        if comparison_result is not None
        and comparison_result.buyers
        and comparison_result.buyers[0].buyer_id in buyers_by_id
        else (available_buyers[0] if available_buyers else None)
    )
    state = {
        "view": "results",
        "buyer": initial_buyer,
        "save_error_message": (
            "Comparison could not be saved. Check your connection and retry."
        ),
        "save_status": (
            "ready"
            if supabase is not None and save_eligible
            else "unavailable"
        ),
    }

    def save_button_label() -> str:
        if state["save_status"] == "saved":
            return "Saved to History"
        if state["save_status"] == "failed":
            return "Retry Save"
        if supabase is None:
            return "Sign in to Save"
        if not save_eligible:
            return "Complete to Save"
        return "Save to History"

    def saved_feedback_message() -> str:
        if comparison_result is not None and comparison_result.status == "incomplete":
            return (
                "Incomplete comparison saved to history. Rankings are unavailable."
            )
        return "Comparison saved to history."

    def on_save_comparison(_event: ft.ControlEvent) -> None:
        if persist_comparison():
            render()
            screen_common.show_feedback(page, saved_feedback_message())
            return
        render()
        screen_common.show_feedback(page, state["save_error_message"])

    def persist_comparison() -> bool:
        if state["save_status"] == "saved":
            return True
        if supabase is None or not save_eligible:
            state["save_status"] = "failed"
            return False
        try:
            buyer_results = _comparison_buyer_records(
                comparison_result,
                buyers_by_id,
            )
            try:
                latitude, longitude = validate_coordinates(
                    getattr(farmer_location, "latitude", None),
                    getattr(farmer_location, "longitude", None),
                )
            except ValueError:
                latitude, longitude = None, None
            comparison_records.save_comparison_record(
                supabase,
                quantity_kg=harvest_quantity_kg,
                location=_comparison_location_text(farmer_location),
                origin_latitude=latitude,
                origin_longitude=longitude,
                buyer_results=buyer_results,
                comparison_status=comparison_result.status,
            )
        except Exception as error:
            cause = error.__cause__ or error
            logging.getLogger(__name__).warning(
                "Farmer comparison save failed (%s): %s",
                type(cause).__name__,
                cause,
            )
            state["save_error_message"] = _save_failure_message(error)
            state["save_status"] = "failed"
            return False
        state["save_status"] = "saved"
        return True

    def show_results(_event: ft.ControlEvent | None = None) -> None:
        state["view"] = "results"
        render()

    def show_details(_event: ft.ControlEvent | None = None) -> None:
        state["view"] = "details"
        render()

    def show_contact(_event: ft.ControlEvent | None = None) -> None:
        state["view"] = "contact"
        render()

    def show_settings(_event: ft.ControlEvent | None = None) -> None:
        state["view"] = "settings"
        render()

    def on_back(_event: ft.ControlEvent) -> None:
        if on_back_callback is not None:
            on_back_callback(_event)
            return
        screen_common.show_feedback(
            page,
            "Back navigation is available when results are opened "
            "from the comparison flow.",
        )

    def on_contact(_event: ft.ControlEvent) -> None:
        show_contact()

    def on_call(_event: ft.ControlEvent) -> None:
        screen_common.show_feedback(
            page,
            (
                "This sample number can't place calls."
                if state["buyer"].is_sample
                else "Calling is not connected yet. Use the displayed number "
                "to contact the buyer."
            ),
        )

    def on_settings_action(label: str) -> Callable[[ft.ControlEvent], None]:
        def show_preview(_event: ft.ControlEvent) -> None:
            screen_common.show_feedback(
                page,
                f"{label} is a frontend preview and isn't connected yet.",
            )

        return show_preview

    def on_new_comparison(_event: ft.ControlEvent) -> None:
        if on_start_new_comparison is not None:
            on_start_new_comparison(_event)
            return
        screen_common.show_feedback(
            page,
            "New comparison setup isn't connected in this preview yet.",
        )

    def on_details(buyer: buyer_details.Buyer) -> Callable[[ft.ControlEvent], None]:
        def open_details(_event: ft.ControlEvent) -> None:
            state["buyer"] = buyer
            state["view"] = "details"
            render()

        return open_details

    root = ft.Container(expand=True, padding=0)
    page.add(root)

    def render(_event: ft.ControlEvent | None = None) -> None:
        width = page.width or screen_common.FRAME_WIDTH
        height = page.height or screen_common.FRAME_HEIGHT
        if width < MOBILE_BREAKPOINT and height >= width:
            scale = min(
                width / screen_common.FRAME_WIDTH,
                height / screen_common.FRAME_HEIGHT,
                1.15,
            )
            if state["view"] == "details":
                screen = buyer_details.mobile_screen(
                    scale,
                    state["buyer"],
                    show_results,
                    on_contact,
                    show_settings,
                    show_results,
                )
            elif state["view"] == "contact":
                screen = buyer_contact.mobile_screen(
                    scale,
                    state["buyer"],
                    show_details,
                    on_call,
                    show_settings,
                    show_results,
                )
            elif state["view"] == "settings":
                screen = app_settings.mobile_screen(
                    scale,
                    on_settings_action,
                    show_results,
                )
            else:
                screen = mobile_screen(
                    scale,
                    on_details,
                    on_back,
                    on_new_comparison,
                    show_settings,
                    show_results,
                    buyers=available_buyers,
                    sample_data=sample_data,
                    empty_message=empty_message,
                    comparison_result=comparison_result,
                    buyers_by_id=buyers_by_id,
                    save_label=save_button_label(),
                    save_enabled=state["save_status"] in ("ready", "failed"),
                    on_save_comparison=on_save_comparison,
                )
            layout = screen_common.mobile_background(
                width,
                height,
                scale,
                screen,
            )
        else:
            if state["view"] == "details":
                screen = buyer_details.desktop_screen(
                    width,
                    height,
                    state["buyer"],
                    show_results,
                    on_contact,
                    show_settings,
                    show_results,
                )
            elif state["view"] == "contact":
                screen = buyer_contact.desktop_screen(
                    width,
                    height,
                    state["buyer"],
                    show_details,
                    on_call,
                    show_settings,
                    show_results,
                )
            elif state["view"] == "settings":
                screen = app_settings.desktop_screen(
                    width,
                    height,
                    on_settings_action,
                    show_results,
                )
            else:
                screen = desktop_screen(
                    width,
                    height,
                    on_details,
                    on_back,
                    on_new_comparison,
                    show_settings,
                    show_results,
                    buyers=available_buyers,
                    sample_data=sample_data,
                    empty_message=empty_message,
                    comparison_result=comparison_result,
                    buyers_by_id=buyers_by_id,
                    save_label=save_button_label(),
                    save_enabled=state["save_status"] in ("ready", "failed"),
                    on_save_comparison=on_save_comparison,
                )
            layout = screen_common.desktop_background(width, height, screen)
        root.content = layout
        page.update()

    page.on_resize = render
    if supabase is not None and save_eligible:
        persist_comparison()
    render()
    if state["save_status"] == "saved":
        screen_common.show_feedback(page, saved_feedback_message())
    elif state["save_status"] == "failed":
        screen_common.show_feedback(
            page,
            (
                "Incomplete comparison could not be saved. Check your connection and retry."
                if comparison_result is not None
                and comparison_result.status == "incomplete"
                else "Comparison could not be saved. Check your connection and retry."
            ),
        )
    elif (
        comparison_result is not None
        and comparison_result.status == "incomplete"
        and state["save_status"] != "saved"
    ):
        screen_common.show_feedback(
            page,
            "This comparison is incomplete and could not be saved to history.",
        )
    elif supabase is not None and load_error is None and comparison_result is None:
        screen_common.show_feedback(
            page,
            "Comparison preferences are incomplete; this comparison was not saved.",
        )


if __name__ == "__main__":
    ft.run(main, assets_dir=str(Path(__file__).resolve().parent / "assets"))
