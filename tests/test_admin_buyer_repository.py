from dataclasses import replace

import pytest

from admin_portal.buyer_repository import InMemoryBuyerRepository
from admin_portal.buyer_viewmodel import BuyerRecordsViewModel
from admin_portal.data import AdminBuyer


@pytest.fixture
def buyer() -> AdminBuyer:
    return AdminBuyer(
        business_name="Pili Rice Mill",
        business_type="Rice Mill",
        active=True,
        offer_status="Verified",
        email="pili@example.com",
        account_identifier="pili-mill-01",
    )


def test_repository_returns_a_copy_of_its_buyer_list(buyer: AdminBuyer) -> None:
    repository = InMemoryBuyerRepository([buyer])

    result = repository.list_buyers()
    result.clear()

    assert repository.list_buyers() == [buyer]


def test_viewmodel_searches_buyers_added_to_repository(buyer: AdminBuyer) -> None:
    repository = InMemoryBuyerRepository()
    viewmodel = BuyerRecordsViewModel(repository)

    viewmodel.add_buyer(buyer)

    assert viewmodel.search("pili") == [buyer]


def test_repository_rejects_duplicate_account_identifier(buyer: AdminBuyer) -> None:
    repository = InMemoryBuyerRepository([buyer])
    duplicate = replace(buyer, business_name="Duplicate Buyer", email="other@example.com")

    with pytest.raises(ValueError, match="already exists"):
        repository.add_buyer(duplicate)


def test_repository_updates_buyer_without_creating_a_second_record(
    buyer: AdminBuyer,
) -> None:
    repository = InMemoryBuyerRepository([buyer])
    updated = replace(buyer, business_name="Pili Updated Rice Mill")

    repository.update_buyer(buyer, updated)

    assert repository.list_buyers() == [updated]


def test_repository_allows_email_change_without_losing_record(
    buyer: AdminBuyer,
) -> None:
    without_identifier = replace(buyer, account_identifier="")
    repository = InMemoryBuyerRepository([without_identifier])
    updated = replace(without_identifier, email="new@example.com")

    repository.update_buyer(without_identifier, updated)

    assert repository.list_buyers() == [updated]


def test_repository_rejects_update_for_missing_buyer(buyer: AdminBuyer) -> None:
    repository = InMemoryBuyerRepository()

    with pytest.raises(KeyError, match="no longer exists"):
        repository.update_buyer(buyer, buyer)


def test_repository_rejects_update_to_an_existing_buyer_identity(
    buyer: AdminBuyer,
) -> None:
    other_buyer = replace(
        buyer,
        business_name="Other Rice Mill",
        email="other@example.com",
        account_identifier="other-mill",
    )
    repository = InMemoryBuyerRepository([buyer, other_buyer])
    duplicate_identity = replace(other_buyer, business_name="Changed Name")

    with pytest.raises(ValueError, match="already exists"):
        repository.update_buyer(buyer, duplicate_identity)
