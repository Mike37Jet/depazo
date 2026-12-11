from collections.abc import Callable
from uuid import UUID

from depazo.application.ports.unit_of_work import UnitOfWork
from depazo.domain.listing_reaction import ListingKey, Reaction
from depazo.domain.search_preview import SearchPreview, preview_search
from depazo.domain.search_profile import SearchProfile


class PreviewUserSearch:
    def __init__(self, open_unit_of_work: Callable[[], UnitOfWork]) -> None:
        self._open_unit_of_work = open_unit_of_work

    async def execute(self, user_id: UUID, profile: SearchProfile) -> SearchPreview:
        async with self._open_unit_of_work() as unit_of_work:
            listings = await unit_of_work.listings.list_active()
            reactions = await unit_of_work.listing_reactions.reactions_for_user(user_id)
        visible = [
            listing
            for listing in listings
            if reactions.get(ListingKey.of(listing)) is not Reaction.DISCARDED
        ]
        return preview_search(visible, profile)
