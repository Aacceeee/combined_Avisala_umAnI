from __future__ import annotations

import ast
from pathlib import Path

from data.admin_portal.buyer_repository import InMemoryBuyerRepository
from viewmodels.admin_portal.buyer_viewmodel import BuyerRecordsViewModel
from data.admin_portal.data import AdminBuyer


def _buyer(name: str, email: str) -> AdminBuyer:
    return AdminBuyer(
        business_name=name,
        business_type="Rice Mill",
        active=True,
        offer_status="No Offer",
        email=email,
    )


def test_buyer_viewmodel_searches_and_adds_without_flet_dependencies() -> None:
    repository = InMemoryBuyerRepository([_buyer("North Mill", "north@example.com")])
    viewmodel = BuyerRecordsViewModel(repository)

    viewmodel.add_buyer(_buyer("South Mill", "south@example.com"))

    assert [buyer.business_name for buyer in viewmodel.search("south")] == [
        "South Mill"
    ]


def test_buyer_viewmodel_updates_through_repository() -> None:
    previous = _buyer("North Mill", "north@example.com")
    updated = _buyer("North Grain Mill", "north@example.com")
    repository = InMemoryBuyerRepository([previous])
    viewmodel = BuyerRecordsViewModel(repository)

    viewmodel.update_buyer(previous, updated)

    assert [buyer.business_name for buyer in viewmodel.search()] == [
        "North Grain Mill"
    ]


def test_buyer_viewmodel_does_not_import_flet() -> None:
    path = (
        Path(__file__).resolve().parents[1]
        / "src"
        / "viewmodels"
        / "admin_portal"
        / "buyer_viewmodel.py"
    )
    tree = ast.parse(path.read_text(encoding="utf-8"))
    imported_modules = {
        alias.name
        for node in ast.walk(tree)
        if isinstance(node, ast.Import)
        for alias in node.names
    }
    imported_modules.update(
        node.module
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom) and node.module is not None
    )

    assert "flet" not in imported_modules
