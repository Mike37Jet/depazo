import httpx
import pytest
import respx

from depazo.application.ports.listing_source import SourceLayoutChangedError
from depazo.infrastructure.http.polite_client import PoliteHttpClient
from depazo.infrastructure.sources.remax.source import ALLOWED_HOSTS, RemaxListingSource
from tests.integration.http_mocks import serve_robots

HOST = "www.remax.com.ec"
SEARCH_URL = f"https://{HOST}/listings/rent"


@respx.mock
async def test_stops_after_a_page_shorter_than_a_full_page(remax_page_html: str) -> None:
    serve_robots(HOST)
    first_page = respx.get(SEARCH_URL, params={"page": "0"}).mock(
        return_value=httpx.Response(200, text=remax_page_html)
    )
    second_page = respx.get(SEARCH_URL, params={"page": "1"}).mock(
        return_value=httpx.Response(200, text=remax_page_html)
    )

    async with PoliteHttpClient(ALLOWED_HOSTS, min_interval_seconds=0) as client:
        listings = [listing async for listing in RemaxListingSource(client).listings(max_pages=5)]

    assert len(listings) == 4
    assert first_page.called
    assert not second_page.called


@respx.mock
async def test_asks_only_for_apartments_for_rent_newest_first(remax_page_html: str) -> None:
    serve_robots(HOST)
    search = respx.get(SEARCH_URL).mock(return_value=httpx.Response(200, text=remax_page_html))

    async with PoliteHttpClient(ALLOWED_HOSTS, min_interval_seconds=0) as client:
        [listing async for listing in RemaxListingSource(client).listings(max_pages=1)]

    query = search.calls.last.request.url.params
    assert query["in:operationId"] == "2"
    assert query["in:typeId"] == "1,14"
    assert query["sort"] == "-createdAt"


@respx.mock
async def test_fails_loudly_when_the_page_is_no_longer_recognized() -> None:
    serve_robots(HOST)
    respx.get(SEARCH_URL).mock(return_value=httpx.Response(200, text="<html>nuevo diseño</html>"))

    async with PoliteHttpClient(ALLOWED_HOSTS, min_interval_seconds=0) as client:
        with pytest.raises(SourceLayoutChangedError):
            [listing async for listing in RemaxListingSource(client).listings(max_pages=1)]
