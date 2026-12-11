from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace

from depazo.application.ports.photo_store import PhotoStore, PhotoStoreError
from depazo.application.ports.unit_of_work import UnitOfWork
from depazo.domain.listing import Listing
from depazo.domain.listing_reaction import ListingKey


@dataclass(frozen=True, slots=True)
class KeptPhotosReport:
    listings: tuple[Listing, ...]
    copied_count: int
    failed_count: int


class KeepListingPhotos:
    def __init__(
        self,
        open_unit_of_work: Callable[[], UnitOfWork],
        photo_store: PhotoStore,
        sources_with_expiring_photos: frozenset[str],
    ) -> None:
        self._open_unit_of_work = open_unit_of_work
        self._photo_store = photo_store
        self._sources = sources_with_expiring_photos

    async def execute(self, listings: Sequence[Listing]) -> KeptPhotosReport:
        kept_urls = await self._already_kept_urls(listings)
        kept_listings: list[Listing] = []
        copied_count = 0
        failed_count = 0
        for listing in listings:
            key = ListingKey.of(listing)
            if key in kept_urls:
                kept_listings.append(replace(listing, image_url=kept_urls[key]))
            elif listing.source not in self._sources or listing.image_url is None:
                kept_listings.append(listing)
            else:
                copied_url = await self._copy(key, listing.image_url)
                copied_count += copied_url is not None
                failed_count += copied_url is None
                kept_listings.append(replace(listing, image_url=copied_url or listing.image_url))
        return KeptPhotosReport(tuple(kept_listings), copied_count, failed_count)

    async def _already_kept_urls(self, listings: Sequence[Listing]) -> dict[ListingKey, str]:
        kept_urls: dict[ListingKey, str] = {}
        async with self._open_unit_of_work() as unit_of_work:
            for listing in listings:
                if listing.source not in self._sources:
                    continue
                key = ListingKey.of(listing)
                previous = await unit_of_work.listings.find(key.source, key.external_id)
                stored_url = self._photo_store.stored_url(key)
                if previous is not None and previous.image_url == stored_url:
                    kept_urls[key] = stored_url
        return kept_urls

    async def _copy(self, key: ListingKey, source_url: str) -> str | None:
        try:
            return await self._photo_store.keep(key, source_url)
        except PhotoStoreError:
            return None
