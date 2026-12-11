from datetime import UTC, datetime

from depazo.application.use_cases.keep_listing_photos import KeepListingPhotos
from depazo.domain.listing_reaction import ListingKey
from tests.builders import a_listing
from tests.fakes import InMemoryListingRepository, InMemoryPhotoStore, InMemoryUnitOfWork

SEEN_AT = datetime(2026, 12, 10, 21, 0, tzinfo=UTC)
FACEBOOK_PHOTO = "https://scontent.fuio5-1.fna.fbcdn.net/v/photo.jpg?oe=6AFDC038"
EXPIRING_SOURCES = frozenset({"marketplace"})


def a_use_case(
    repository: InMemoryListingRepository, photo_store: InMemoryPhotoStore
) -> KeepListingPhotos:
    return KeepListingPhotos(lambda: InMemoryUnitOfWork(repository), photo_store, EXPIRING_SOURCES)


async def test_keeps_a_copy_of_a_new_marketplace_photo() -> None:
    photo_store = InMemoryPhotoStore()
    listing = a_listing(source="marketplace", external_id="1", image_url=FACEBOOK_PHOTO)

    report = await a_use_case(InMemoryListingRepository(), photo_store).execute([listing])

    assert report.listings[0].image_url == "https://storage.example.com/marketplace/1.webp"
    assert report.copied_count == 1
    assert photo_store.downloaded_urls == [FACEBOOK_PHOTO]


async def test_reuses_the_copy_it_already_kept() -> None:
    photo_store = InMemoryPhotoStore()
    repository = InMemoryListingRepository()
    kept_url = photo_store.stored_url(ListingKey("marketplace", "1"))
    await repository.save(
        a_listing(source="marketplace", external_id="1", image_url=kept_url), SEEN_AT
    )
    listing = a_listing(source="marketplace", external_id="1", image_url=FACEBOOK_PHOTO)

    report = await a_use_case(repository, photo_store).execute([listing])

    assert report.listings[0].image_url == kept_url
    assert report.copied_count == 0
    assert photo_store.downloaded_urls == []


async def test_keeps_the_original_url_when_the_copy_fails() -> None:
    photo_store = InMemoryPhotoStore(unreadable_urls=frozenset({FACEBOOK_PHOTO}))
    listing = a_listing(source="marketplace", external_id="1", image_url=FACEBOOK_PHOTO)

    report = await a_use_case(InMemoryListingRepository(), photo_store).execute([listing])

    assert report.listings[0].image_url == FACEBOOK_PHOTO
    assert report.failed_count == 1


async def test_leaves_photos_that_do_not_expire_alone() -> None:
    photo_store = InMemoryPhotoStore()
    listing = a_listing(source="icasas", image_url="https://www.icasas.ec/photo.jpg")

    report = await a_use_case(InMemoryListingRepository(), photo_store).execute([listing])

    assert report.listings == (listing,)
    assert photo_store.downloaded_urls == []
