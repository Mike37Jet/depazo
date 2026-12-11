from collections.abc import Sequence
from typing import Protocol

from depazo.domain.listing_reaction import ListingKey


class PhotoStoreError(Exception):
    pass


class PhotoStore(Protocol):
    def stored_url(self, key: ListingKey) -> str: ...

    async def keep(self, key: ListingKey, source_url: str) -> str: ...

    async def discard(self, keys: Sequence[ListingKey]) -> None: ...

    async def stored_keys(self, source: str) -> Sequence[ListingKey]: ...
