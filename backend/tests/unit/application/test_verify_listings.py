from datetime import UTC, datetime, timedelta
from uuid import uuid4

from depazo.application.use_cases.verify_listings import VerifyListings
from depazo.domain.listing_reaction import ListingKey, Reaction
from depazo.domain.listing_verification import ListingStatus, VerifiedListing
from tests.builders import a_listing
from tests.fakes import InMemoryListingRepository, InMemoryUnitOfWork

NOW = datetime(2026, 12, 10, 12, 0, tzinfo=UTC)
TWO_DAYS_AGO = NOW - timedelta(days=2)


def a_use_case(unit_of_work: InMemoryUnitOfWork) -> VerifyListings:
    return VerifyListings(lambda: unit_of_work, lambda: NOW)


def verified(external_id: str, status: ListingStatus, source: str = "plusvalia") -> VerifiedListing:
    return VerifiedListing(ListingKey(source=source, external_id=external_id), status)


async def a_repository_with(*seen: tuple[str, datetime]) -> InMemoryListingRepository:
    repository = InMemoryListingRepository()
    for external_id, seen_at in seen:
        await repository.save(a_listing(source="plusvalia", external_id=external_id), seen_at)
    return repository


async def test_retires_the_listings_reported_offline() -> None:
    repository = await a_repository_with(("gone", TWO_DAYS_AGO), ("kept", TWO_DAYS_AGO))
    unit_of_work = InMemoryUnitOfWork(repository)

    report = await a_use_case(unit_of_work).execute(
        "plusvalia", [verified("gone", ListingStatus.OFFLINE)], 0
    )

    assert report.retired_count == 1
    assert [listing.external_id for listing in await repository.list_active()] == ["kept"]
    assert unit_of_work.committed


async def test_marks_the_listings_reported_published_as_seen_now() -> None:
    repository = await a_repository_with(("listed", TWO_DAYS_AGO))

    report = await a_use_case(InMemoryUnitOfWork(repository)).execute(
        "plusvalia", [verified("listed", ListingStatus.PUBLISHED)], 0
    )

    assert report.confirmed_count == 1
    assert repository.saved[("plusvalia", "listed")][1] == NOW


async def test_changes_nothing_for_unrecognized_pages_or_other_sources() -> None:
    repository = await a_repository_with(("unclear", TWO_DAYS_AGO))
    await repository.save(a_listing(source="icasas", external_id="other"), TWO_DAYS_AGO)

    report = await a_use_case(InMemoryUnitOfWork(repository)).execute(
        "plusvalia",
        [
            verified("unclear", ListingStatus.UNRECOGNIZED),
            verified("other", ListingStatus.OFFLINE, source="icasas"),
        ],
        0,
    )

    assert (report.retired_count, report.confirmed_count) == (0, 0)
    assert len(await repository.list_active()) == 2
    assert repository.saved[("plusvalia", "unclear")][1] == TWO_DAYS_AGO


async def test_offers_saved_listings_first_then_the_longest_unseen() -> None:
    repository = await a_repository_with(
        ("oldest", NOW - timedelta(days=9)),
        ("older", NOW - timedelta(days=5)),
        ("favorite", NOW - timedelta(days=2)),
        ("fresh", NOW - timedelta(hours=3)),
    )
    unit_of_work = InMemoryUnitOfWork(repository)
    await unit_of_work.listing_reactions.react(
        uuid4(), ListingKey("plusvalia", "favorite"), Reaction.SAVED, NOW
    )

    report = await a_use_case(unit_of_work).execute("plusvalia", [], 3)

    assert [listing.external_id for listing in report.due] == ["favorite", "oldest", "older"]


async def test_does_not_offer_what_it_just_verified() -> None:
    repository = await a_repository_with(("listed", TWO_DAYS_AGO), ("gone", TWO_DAYS_AGO))

    report = await a_use_case(InMemoryUnitOfWork(repository)).execute(
        "plusvalia",
        [verified("listed", ListingStatus.PUBLISHED), verified("gone", ListingStatus.OFFLINE)],
        3,
    )

    assert report.due == ()
