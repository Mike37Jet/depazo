from collections.abc import Callable, Iterable, Mapping
from datetime import datetime, timedelta

from depazo.application.ports.unit_of_work import UnitOfWork

DEFAULT_SHELF_LIFE = timedelta(days=30)


class RetireUnseenListings:
    def __init__(
        self,
        open_unit_of_work: Callable[[], UnitOfWork],
        clock: Callable[[], datetime],
        shelf_lives: Mapping[str, timedelta],
    ) -> None:
        self._open_unit_of_work = open_unit_of_work
        self._clock = clock
        self._shelf_lives = shelf_lives

    async def execute(self, sources: Iterable[str]) -> int:
        now = self._clock()
        retired_count = 0
        async with self._open_unit_of_work() as unit_of_work:
            for source in sorted(set(sources)):
                seen_before = now - self._shelf_lives.get(source, DEFAULT_SHELF_LIFE)
                retired_count += await unit_of_work.listings.retire_unseen(source, seen_before)
            await unit_of_work.commit()
        return retired_count
