from __future__ import annotations

from collections.abc import Iterable
from typing import Protocol

from admin_portal.data import AdminBuyer


class BuyerRepository(Protocol):
    def list_buyers(self) -> list[AdminBuyer]: ...

    def add_buyer(self, buyer: AdminBuyer) -> None: ...

    def update_buyer(self, previous: AdminBuyer, updated: AdminBuyer) -> None: ...


class InMemoryBuyerRepository:
    """Temporary adapter until the persistent repository is ready."""

    def __init__(self, buyers: Iterable[AdminBuyer] = ()) -> None:
        self._buyers = list(buyers)

    def list_buyers(self) -> list[AdminBuyer]:
        return list(self._buyers)

    def add_buyer(self, buyer: AdminBuyer) -> None:
        identity = _buyer_identity(buyer)
        if not identity[1]:
            raise ValueError("A buyer needs an account identifier or email.")
        if any(_buyer_identity(existing) == identity for existing in self._buyers):
            raise ValueError("A buyer with that account identifier or email already exists.")
        self._buyers.append(buyer)

    def update_buyer(self, previous: AdminBuyer, updated: AdminBuyer) -> None:
        previous_identity = _buyer_identity(previous)
        index = next(
            (
                index
                for index, buyer in enumerate(self._buyers)
                if _buyer_identity(buyer) == previous_identity
            ),
            None,
        )
        if index is None:
            raise KeyError("The buyer record no longer exists.")

        updated_identity = _buyer_identity(updated)
        if not updated_identity[1]:
            raise ValueError("A buyer needs an account identifier or email.")
        if any(
            other_index != index and _buyer_identity(buyer) == updated_identity
            for other_index, buyer in enumerate(self._buyers)
        ):
            raise ValueError("A buyer with that account identifier or email already exists.")

        self._buyers[index] = updated


def _buyer_identity(buyer: AdminBuyer) -> tuple[str, str]:
    identifier = buyer.account_identifier.strip().casefold()
    if identifier:
        return "account", identifier
    return "email", buyer.email.strip().casefold()
