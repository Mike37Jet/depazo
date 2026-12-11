from datetime import UTC, datetime

from depazo.application.use_cases.prune_listing_photos import PruneListingPhotos
from depazo.domain.listing_reaction import ListingKey
from tests.builders import a_listing
from tests.fakes import InMemoryListingRepository, InMemoryPhotoStore, InMemoryUnitOfWork

SEEN_AT = datetime(2026, 12, 10, 21, 0, tzinfo=UTC)


async def test_deletes_photos_without_an_active_listing() -> None:
    repository = InMemoryListingRepository()
    await repository.save(a_listing(source="marketplace", external_id="active"), SEEN_AT)
    photo_store = InMemoryPhotoStore(
        stored={ListingKey("marketplace", "active"), ListingKey("marketplace", "orphan")}
    )
    use_case = PruneListingPhotos(
        lambda: InMemoryUnitOfWork(repository), photo_store, frozenset({"marketplace"})
    )

    pruned_count = await use_case.execute()

    assert pruned_count == 1
    assert photo_store.stored == {ListingKey("marketplace", "active")}
