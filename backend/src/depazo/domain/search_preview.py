from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from decimal import ROUND_CEILING, Decimal
from enum import StrEnum

from depazo.domain.listing import Listing
from depazo.domain.scoring import RejectionReason, monthly_cost_usd, score_listing
from depazo.domain.search_profile import SearchProfile

PRICE_REJECTIONS = frozenset({RejectionReason.OVER_BUDGET, RejectionReason.UNDER_MINIMUM_PRICE})
BUDGET_ROUNDING_USD = Decimal(50)
MAX_BUDGET_RAISE_SHARE = Decimal("1.3")
LISTINGS_WORTH_A_BUDGET_RAISE = 5
MAX_SUGGESTIONS = 3


class Relaxation(StrEnum):
    RAISE_MAX_COST = "raise_max_cost"
    DROP_MIN_COST = "drop_min_cost"
    DROP_MIN_BEDROOMS = "drop_min_bedrooms"
    DROP_MAX_BEDROOMS = "drop_max_bedrooms"
    DROP_MIN_BATHROOMS = "drop_min_bathrooms"
    DROP_MIN_AREA = "drop_min_area"


@dataclass(frozen=True, slots=True)
class Suggestion:
    relaxation: Relaxation
    gained_count: int
    max_monthly_cost_usd: Decimal | None = None


@dataclass(frozen=True, slots=True)
class SearchPreview:
    match_scores: tuple[int, ...]
    monthly_costs_usd: tuple[Decimal, ...]
    suggestions: tuple[Suggestion, ...]

    def match_count(self, min_score: int) -> int:
        return sum(1 for score in self.match_scores if score >= min_score)


def preview_search(listings: Sequence[Listing], profile: SearchProfile) -> SearchPreview:
    results = [(listing, score_listing(listing, profile)) for listing in listings]
    match_scores = sorted(
        (result.total for _, result in results if result.passed_hard_filters), reverse=True
    )
    monthly_costs = sorted(
        cost
        for listing, result in results
        if set(result.rejection_reasons) <= PRICE_REJECTIONS
        and (cost := monthly_cost_usd(listing, profile)) is not None
    )
    return SearchPreview(
        match_scores=tuple(match_scores),
        monthly_costs_usd=tuple(monthly_costs),
        suggestions=_suggestions(listings, profile),
    )


def _suggestions(listings: Sequence[Listing], profile: SearchProfile) -> tuple[Suggestion, ...]:
    current_count = _match_count(listings, profile)
    candidates = [
        _suggest(relaxation, relaxed, listings, current_count)
        for relaxation, relaxed in _relaxed_profiles(listings, profile)
    ]
    useful = [suggestion for suggestion in candidates if suggestion.gained_count > 0]
    return tuple(sorted(useful, key=lambda suggestion: -suggestion.gained_count)[:MAX_SUGGESTIONS])


def _suggest(
    relaxation: Relaxation,
    relaxed: SearchProfile,
    listings: Sequence[Listing],
    current_count: int,
) -> Suggestion:
    raised_budget = (
        relaxed.max_monthly_cost_usd if relaxation is Relaxation.RAISE_MAX_COST else None
    )
    return Suggestion(
        relaxation=relaxation,
        gained_count=_match_count(listings, relaxed) - current_count,
        max_monthly_cost_usd=raised_budget,
    )


def _relaxed_profiles(
    listings: Sequence[Listing], profile: SearchProfile
) -> list[tuple[Relaxation, SearchProfile]]:
    optional_drops: list[tuple[Relaxation, bool, Callable[[], SearchProfile]]] = [
        (
            Relaxation.DROP_MIN_COST,
            profile.min_monthly_cost_usd is not None,
            lambda: replace(profile, min_monthly_cost_usd=None),
        ),
        (
            Relaxation.DROP_MIN_BEDROOMS,
            profile.min_bedrooms is not None,
            lambda: replace(profile, min_bedrooms=None),
        ),
        (
            Relaxation.DROP_MAX_BEDROOMS,
            profile.max_bedrooms is not None,
            lambda: replace(profile, max_bedrooms=None),
        ),
        (
            Relaxation.DROP_MIN_BATHROOMS,
            profile.min_bathrooms is not None,
            lambda: replace(profile, min_bathrooms=None),
        ),
        (
            Relaxation.DROP_MIN_AREA,
            profile.min_area_m2 is not None,
            lambda: replace(profile, min_area_m2=None),
        ),
    ]
    relaxed = [(relaxation, relax()) for relaxation, applies, relax in optional_drops if applies]
    raised_budget = _raised_budget(listings, profile)
    if raised_budget is not None:
        relaxed.append(
            (Relaxation.RAISE_MAX_COST, replace(profile, max_monthly_cost_usd=raised_budget))
        )
    return relaxed


def _raised_budget(listings: Sequence[Listing], profile: SearchProfile) -> Decimal | None:
    over_budget_costs = sorted(
        cost
        for listing in listings
        if score_listing(listing, profile).rejection_reasons == (RejectionReason.OVER_BUDGET,)
        and (cost := monthly_cost_usd(listing, profile)) is not None
    )
    if not over_budget_costs:
        return None
    target_cost = over_budget_costs[min(LISTINGS_WORTH_A_BUDGET_RAISE, len(over_budget_costs)) - 1]
    ceiling = profile.max_monthly_cost_usd * MAX_BUDGET_RAISE_SHARE
    raised = _rounded_up(min(target_cost, ceiling))
    return raised if raised > profile.max_monthly_cost_usd else None


def _rounded_up(amount: Decimal) -> Decimal:
    steps = (amount / BUDGET_ROUNDING_USD).to_integral_value(rounding=ROUND_CEILING)
    return steps * BUDGET_ROUNDING_USD


def _match_count(listings: Sequence[Listing], profile: SearchProfile) -> int:
    return sum(
        1
        for listing in listings
        if (result := score_listing(listing, profile)).passed_hard_filters
        and result.total >= profile.min_score
    )
