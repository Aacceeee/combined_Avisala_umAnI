import pytest

from admin_portal.data import AdminBuyer, search_buyers


@pytest.fixture
def buyer() -> AdminBuyer:
    return AdminBuyer(
        business_name="Pili Rice Mill",
        business_type="Rice Mill",
        active=True,
        offer_status="Verified",
        address="Pili, Camarines Sur",
        contact_number="09123456789",
        email="pili@example.com",
        buyer_verification_status="Verified",
        account_identifier="pili-mill-01",
    )


@pytest.mark.parametrize(
    "query",
    [
        "pili rice",
        "rice mill",
        "camarines",
        "091234",
        "pili@example",
        "verified",
        "pili-mill-01",
    ],
)
def test_search_matches_buyer_record_fields(query: str, buyer: AdminBuyer) -> None:
    assert search_buyers([buyer], query) == [buyer]


def test_search_trims_and_ignores_case(buyer: AdminBuyer) -> None:
    assert search_buyers([buyer], "  PILI RICE  ") == [buyer]


def test_blank_search_returns_all_buyers_without_mutating_input(
    buyer: AdminBuyer,
) -> None:
    buyers = [buyer]

    result = search_buyers(buyers, " \t ")

    assert result == buyers
    assert result is not buyers


def test_search_without_matches_returns_empty_list(buyer: AdminBuyer) -> None:
    assert search_buyers([buyer], "not present") == []
