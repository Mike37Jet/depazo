from datetime import UTC, datetime, timedelta

from depazo.application.use_cases.retire_unseen_listings import RetireUnseenListings
from depazo.domain.listing_reaction import ListingKey
from tests.builders import a_listing
from tests.fakes import InMemoryListingRepository, InMemoryPhotoStore, InMemoryUnitOfWork

NOW = datetime(2026, 12, 10, 12, 0, tzinfo=UTC)
SHELF_LIVES = {"icasas": timedelta(days=2)}


def a_use_case(
    repository: InMemoryListingRepository,
) -> tuple[RetireUnseenListings, InMemoryUnitOfWork]:
    unit_of_work = InMemoryUnitOfWork(repository)
    return RetireUnseenListings(lambda: unit_of_work, lambda: NOW, SHELF_LIVES), unit_of_work


async def test_retires_listings_not_seen_within_their_source_shelf_life() -> None:
    repository = InMemoryListingRepository()
    await repository.save(a_listing(source="icasas", external_id="gone"), NOW - timedelta(days=3))
    await repository.save(a_listing(source="icasas", external_id="listed"), NOW)
    use_case, unit_of_work = a_use_case(repository)

    report = await use_case.execute(["icasas"])

    assert report.retired_count == 1
    assert [listing.external_id for listing in await repository.list_active()] == ["listed"]
    assert unit_of_work.committed


async def test_gives_sources_without_their_own_shelf_life_thirty_days() -> None:
    repository = InMemoryListingRepository()
    await repository.save(
        a_listing(source="plusvalia", external_id="recent"), NOW - timedelta(days=20)
    )
    await repository.save(
        a_listing(source="plusvalia", external_id="old"), NOW - timedelta(days=31)
    )
    use_case, _ = a_use_case(repository)

    await use_case.execute(["plusvalia"])

    assert [listing.external_id for listing in await repository.list_active()] == ["recent"]


async def test_leaves_other_sources_untouched() -> None:
    repository = InMemoryListingRepository()
    await repository.save(
        a_listing(source="marketplace", external_id="old"), NOW - timedelta(days=90)
    )
    use_case, _ = a_use_case(repository)

    report = await use_case.execute(["icasas"])

    assert report.retired_count == 0
    assert len(await repository.list_active()) == 1


async def test_deletes_the_kept_photos_of_retired_listings() -> None:
    repository = InMemoryListingRepository()
    await repository.save(a_listing(source="icasas", external_id="gone"), NOW - timedelta(days=3))
    photo_store = InMemoryPhotoStore(stored={ListingKey("icasas", "gone")})
    use_case = RetireUnseenListings(
        lambda: InMemoryUnitOfWork(repository), lambda: NOW, SHELF_LIVES, photo_store
    )

    report = await use_case.execute(["icasas"])

    assert photo_store.stored == set()
    assert not report.are_photos_left_for_pruning


async def test_still_retires_when_the_photos_cannot_be_deleted() -> None:
    repository = InMemoryListingRepository()
    await repository.save(a_listing(source="icasas", external_id="gone"), NOW - timedelta(days=3))
    photo_store = InMemoryPhotoStore(stored={ListingKey("icasas", "gone")}, is_down=True)
    use_case = RetireUnseenListings(
        lambda: InMemoryUnitOfWork(repository), lambda: NOW, SHELF_LIVES, photo_store
    )

    report = await use_case.execute(["icasas"])

    assert report.retired_count == 1
    assert report.are_photos_left_for_pruning
    assert await repository.list_active() == []
