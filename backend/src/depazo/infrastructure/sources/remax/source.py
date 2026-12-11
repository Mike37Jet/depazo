from collections.abc import AsyncIterator
from datetime import timedelta

from depazo.application.ports.listing_source import SourceLayoutChangedError
from depazo.domain.listing import Listing
from depazo.infrastructure.http.polite_client import PageFetcher
from depazo.infrastructure.sources.remax.parser import (
    BASE_URL,
    SITE_HOST,
    SOURCE_NAME,
    UnreadablePageError,
    parse_listing_page,
)

ALLOWED_HOSTS = frozenset({SITE_HOST})
SHELF_LIFE = timedelta(days=3)
MIN_INTERVAL_SECONDS = 5.0
PAGE_SIZE = 96
RENT_OPERATION_ID = 2
APARTMENT_TYPE_IDS = "1,14"


class RemaxListingSource:
    def __init__(self, fetcher: PageFetcher) -> None:
        self._fetcher = fetcher

    @property
    def name(self) -> str:
        return SOURCE_NAME

    async def listings(self, max_pages: int) -> AsyncIterator[Listing]:
        for page_number in range(max_pages):
            page_url = self._page_url(page_number)
            html = await self._fetcher.get_text(page_url)
            try:
                page_listings, item_count = parse_listing_page(html)
            except UnreadablePageError as error:
                raise SourceLayoutChangedError(
                    f"{SOURCE_NAME} page not recognized at {page_url}; update the parser"
                ) from error
            for listing in page_listings:
                yield listing
            if item_count < PAGE_SIZE:
                return

    @staticmethod
    def _page_url(page_number: int) -> str:
        return (
            f"{BASE_URL}/listings/rent?page={page_number}&pageSize={PAGE_SIZE}"
            f"&sort=-createdAt&in:operationId={RENT_OPERATION_ID}&in:typeId={APARTMENT_TYPE_IDS}"
        )
