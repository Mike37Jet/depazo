from collections.abc import Callable

from depazo.application.ports.photo_store import PhotoStore
from depazo.application.ports.unit_of_work import UnitOfWork
from depazo.domain.listing_reaction import ListingKey


class PruneListingPhotos:
    def __init__(
        self,
        open_unit_of_work: Callable[[], UnitOfWork],
        photo_store: PhotoStore,
        sources_with_expiring_photos: frozenset[str],
    ) -> None:
        self._open_unit_of_work = open_unit_of_work
        self._photo_store = photo_store
        self._sources = sources_with_expiring_photos

    async def execute(self) -> int:
        async with self._open_unit_of_work() as unit_of_work:
            active_keys = {
                ListingKey.of(listing) for listing in await unit_of_work.listings.list_active()
            }
        orphan_keys = [
            key
            for source in sorted(self._sources)
            for key in await self._photo_store.stored_keys(source)
            if key not in active_keys
        ]
        if orphan_keys:
            await self._photo_store.discard(orphan_keys)
        return len(orphan_keys)
