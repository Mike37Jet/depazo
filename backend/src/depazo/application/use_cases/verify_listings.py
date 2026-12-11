from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta

from depazo.application.ports.unit_of_work import UnitOfWork
from depazo.domain.listing import Listing
from depazo.domain.listing_reaction import ListingKey
from depazo.domain.listing_verification import ListingStatus, VerifiedListing

RECHECK_INTERVAL = timedelta(days=1)


@dataclass(frozen=True, slots=True)
class VerificationReport:
    retired_count: int
    confirmed_count: int
    due: tuple[Listing, ...]


class VerifyListings:
    def __init__(
        self, open_unit_of_work: Callable[[], UnitOfWork], clock: Callable[[], datetime]
    ) -> None:
        self._open_unit_of_work = open_unit_of_work
        self._clock = clock

    async def execute(
        self, source: str, verified: Sequence[VerifiedListing], limit: int
    ) -> VerificationReport:
        now = self._clock()
        async with self._open_unit_of_work() as unit_of_work:
            retired = await unit_of_work.listings.retire(
                _keys_with(verified, source, ListingStatus.OFFLINE)
            )
            confirmed_count = await unit_of_work.listings.mark_seen(
                _keys_with(verified, source, ListingStatus.PUBLISHED), now
            )
            due = (
                await unit_of_work.listings.list_due_for_verification(
                    source, now - RECHECK_INTERVAL, limit
                )
                if limit > 0
                else ()
            )
            await unit_of_work.commit()
        return VerificationReport(
            retired_count=len(retired), confirmed_count=confirmed_count, due=tuple(due)
        )


def _keys_with(
    verified: Sequence[VerifiedListing], source: str, status: ListingStatus
) -> list[ListingKey]:
    return sorted(
        {item.key for item in verified if item.status is status and item.key.source == source},
        key=lambda key: key.external_id,
    )
