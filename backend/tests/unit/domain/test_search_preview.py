from decimal import Decimal

from hypothesis import given
from hypothesis import strategies as st

from depazo.domain.listing import Listing
from depazo.domain.search_preview import Relaxation, preview_search
from tests.builders import a_listing, a_profile


def listings_costing(*rents: int) -> list[Listing]:
    return [
        a_listing(
            external_id=f"rent-{rent}-{index}", monthly_rent_usd=Decimal(rent), condo_fee_usd=None
        )
        for index, rent in enumerate(rents)
    ]


def test_counts_only_matches_that_reach_the_minimum_score() -> None:
    listings = listings_costing(500, 700, 950)
    profile = a_profile(max_monthly_cost_usd=Decimal(1000), min_score=0)

    preview = preview_search(listings, profile)

    assert len(preview.match_scores) == 3
    assert preview.match_scores == tuple(sorted(preview.match_scores, reverse=True))
    assert preview.match_count(min_score=101) == 0


def test_shows_the_costs_of_listings_that_only_fail_on_price() -> None:
    listings = [*listings_costing(400, 1200), a_listing(external_id="small", area_m2=Decimal(20))]
    profile = a_profile(max_monthly_cost_usd=Decimal(1000), min_area_m2=Decimal(50))

    preview = preview_search(listings, profile)

    assert preview.monthly_costs_usd == (Decimal(400), Decimal(1200))


def test_suggests_a_rounded_budget_that_adds_listings() -> None:
    listings = listings_costing(600, 1020, 1030)
    profile = a_profile(max_monthly_cost_usd=Decimal(1000), min_score=0)

    preview = preview_search(listings, profile)

    assert preview.suggestions[0].relaxation is Relaxation.RAISE_MAX_COST
    assert preview.suggestions[0].max_monthly_cost_usd == Decimal(1050)
    assert preview.suggestions[0].gained_count == 2


def test_never_suggests_more_than_thirty_percent_over_budget() -> None:
    listings = listings_costing(5000)
    profile = a_profile(max_monthly_cost_usd=Decimal(1000), min_score=0)

    preview = preview_search(listings, profile)

    assert preview.suggestions == ()


def test_suggests_dropping_the_filter_that_hides_the_most_listings() -> None:
    listings = [
        a_listing(external_id="one-bath", bathrooms=1),
        a_listing(external_id="small", area_m2=Decimal(40), bathrooms=3),
        a_listing(external_id="other-small", area_m2=Decimal(45), bathrooms=3),
    ]
    profile = a_profile(min_bathrooms=2, min_area_m2=Decimal(60), min_score=0)

    preview = preview_search(listings, profile)

    assert [(item.relaxation, item.gained_count) for item in preview.suggestions] == [
        (Relaxation.DROP_MIN_AREA, 2),
        (Relaxation.DROP_MIN_BATHROOMS, 1),
    ]


@given(st.lists(st.integers(min_value=100, max_value=3000), max_size=12))
def test_every_suggestion_shows_more_listings(rents: list[int]) -> None:
    profile = a_profile(max_monthly_cost_usd=Decimal(900), min_bedrooms=3, min_score=0)

    preview = preview_search(listings_costing(*rents), profile)

    assert all(suggestion.gained_count > 0 for suggestion in preview.suggestions)
    assert len(preview.suggestions) <= 3
