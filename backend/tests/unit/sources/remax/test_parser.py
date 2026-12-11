import json
from decimal import Decimal

import pytest

from depazo.infrastructure.sources.remax.parser import UnreadablePageError, parse_listing_page


def test_keeps_only_quito_apartments_with_a_listing_each(remax_page_html: str) -> None:
    listings, item_count = parse_listing_page(remax_page_html)

    assert item_count == 5
    assert [listing.external_id for listing in listings] == ["71420", "71436", "71453", "99999"]
    assert all(listing.source == "remax" and listing.city == "Quito" for listing in listings)


def test_reads_rent_condo_fee_rooms_area_and_place(remax_page_html: str) -> None:
    listing = parse_listing_page(remax_page_html)[0][0]

    assert listing.url == "https://www.remax.com.ec/listings/renta-suite-tomas-de-bermur"
    assert listing.monthly_rent_usd == Decimal(640)
    assert listing.condo_fee_usd == Decimal(20)
    assert listing.area_m2 == Decimal(130)
    assert listing.bedrooms == 1
    assert listing.bathrooms == 2
    assert listing.neighborhood == "Batan Alto"
    assert listing.location is not None
    assert listing.location.latitude == pytest.approx(-0.1753073)
    assert listing.location.longitude == pytest.approx(-78.4716589)
    assert listing.image_url is not None
    assert listing.image_url.startswith("https://d2hy2ig0r5r41b.cloudfront.net/listings/")


def test_leaves_rent_empty_when_the_price_is_hidden(remax_page_html: str) -> None:
    hidden = parse_listing_page(remax_page_html)[0][-1]

    assert hidden.monthly_rent_usd is None
    assert hidden.condo_fee_usd is None


def test_skips_an_item_that_does_not_match_the_expected_shape(remax_page_html: str) -> None:
    broken = remax_page_html.replace('"slug": "precio-a-consultar"', '"slug": "Not A Slug!"')

    listings, item_count = parse_listing_page(broken)

    assert item_count == 5
    assert "99999" not in [listing.external_id for listing in listings]


@pytest.mark.parametrize(
    "html",
    [
        "<html><body>redesigned</body></html>",
        '<script id="ng-state" type="application/json">not json</script>',
        '<script id="ng-state" type="application/json">{"1": {"u": "/currencies"}}</script>',
        '<script id="ng-state" type="application/json">'
        + json.dumps({"1": {"u": "/listings/findAll", "b": {"data": {"items": []}}}})
        + "</script>",
    ],
)
def test_rejects_a_page_without_a_readable_listings_response(html: str) -> None:
    with pytest.raises(UnreadablePageError):
        parse_listing_page(html)
