from __future__ import annotations

from data.admin_portal.buyer_repository import BuyerRepository
from data.admin_portal.data import AdminBuyer, search_buyers


class BuyerRecordsViewModel:
    """Expose buyer-list actions without coupling the state layer to Flet."""

    def __init__(self, repository: BuyerRepository) -> None:
        self._repository = repository
        self._search_query = ""

    @property
    def search_query(self) -> str:
        return self._search_query

    def set_search_query(self, query: str) -> None:
        self._search_query = query

    def search(self, query: str | None = None) -> list[AdminBuyer]:
        """Return buyer records matching the current search query."""
        if query is not None:
            self.set_search_query(query)
        return search_buyers(
            self._repository.list_buyers(),
            self._search_query,
        )

    def add_buyer(self, buyer: AdminBuyer) -> None:
        """Add a buyer through the configured repository."""
        self._repository.add_buyer(buyer)

    def update_buyer(self, previous: AdminBuyer, updated: AdminBuyer) -> None:
        """Persist a buyer update through the configured repository."""
        self._repository.update_buyer(previous, updated)
