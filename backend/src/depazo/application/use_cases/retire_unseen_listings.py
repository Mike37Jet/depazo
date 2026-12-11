from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta

from depazo.application.ports.photo_store import PhotoStore, PhotoStoreError
from depazo.application.ports.unit_of_work import UnitOfWork
from depazo.domain.listing_reaction import ListingKey

DEFAULT_SHELF_LIFE = timedelta(days=30)


@dataclass(frozen=True, slots=True)
class RetirementReport:
    retired_count: int
    are_photos_left_for_pruning: bool


class RetireUnseenListings:
    def __init__(
        self,
        open_unit_of_work: Callable[[], UnitOfWork],
        clock: Callable[[], datetime],
        shelf_lives: Mapping[str, timedelta],
        photo_store: PhotoStore | None = None,
    ) -> None:
        self._open_unit_of_work = open_unit_of_work
        self._clock = clock
        self._shelf_lives = shelf_lives
        self._photo_store = photo_store

    async def execute(self, sources: Iterable[str]) -> RetirementReport:
        now = self._clock()
        retired_keys: list[ListingKey] = []
        async with self._open_unit_of_work() as unit_of_work:
            for source in sorted(set(sources)):
                seen_before = now - self._shelf_lives.get(source, DEFAULT_SHELF_LIFE)
                retired_keys += await unit_of_work.listings.retire_unseen(source, seen_before)
            await unit_of_work.commit()
        return RetirementReport(
            retired_count=len(retired_keys),
            are_photos_left_for_pruning=not await self._discard_photos(retired_keys),
        )

    async def _discard_photos(self, keys: list[ListingKey]) -> bool:
        if self._photo_store is None or not keys:
            return True
        try:
            await self._photo_store.discard(keys)
        except PhotoStoreError:
            return False
        return True
