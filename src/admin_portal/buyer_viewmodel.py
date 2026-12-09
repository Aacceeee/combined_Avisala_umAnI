from __future__ import annotations

from admin_portal.buyer_repository import BuyerRepository
from admin_portal.data import AdminBuyer, search_buyers


class BuyerRecordsViewModel:
    """Expose buyer-list actions without coupling the state layer to Flet."""

    def __init__(self, repository: BuyerRepository) -> None:
        self._repository = repository

    def search(self, query: str = "") -> list[AdminBuyer]:
        """Return buyer records matching the current search query."""
        return search_buyers(self._repository.list_buyers(), query)

    def add_buyer(self, buyer: AdminBuyer) -> None:
        """Add a buyer through the configured repository."""
        self._repository.add_buyer(buyer)

    def update_buyer(self, previous: AdminBuyer, updated: AdminBuyer) -> None:
        """Persist a buyer update through the configured repository."""
        self._repository.update_buyer(previous, updated)
