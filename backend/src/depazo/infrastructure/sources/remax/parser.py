import json
import re
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from selectolax.lexbor import LexborHTMLParser

from depazo.domain.listing import GeoPoint, InvalidListingError, Listing, plausible_apartment_area
from depazo.infrastructure.sources.phone_numbers import without_phone_numbers

SOURCE_NAME = "remax"
SITE_HOST = "www.remax.com.ec"
BASE_URL = f"https://{SITE_HOST}"
PHOTO_BASE_URL = "https://d2hy2ig0r5r41b.cloudfront.net"
EMBEDDED_STATE_SELECTOR = "script#ng-state"
LISTINGS_ENDPOINT = "/listings/find"
CITY = "Quito"
PROVINCE = "Pichincha"
QUITO_SUFFIX = (CITY, PROVINCE)
RENT_OPERATION = "rent"
APARTMENT_TYPES = frozenset({"departamento", "penthouse"})
WHITESPACE_PATTERN = re.compile(r"\s+")
MAX_ROOM_COUNT = 20


class UnreadablePageError(ValueError):
    pass


class _Model(BaseModel):
    model_config = ConfigDict(frozen=True, extra="ignore")


class _Option(_Model):
    value: Annotated[str, Field(max_length=60)]


class _Photo(_Model):
    raw_value: Annotated[str, Field(alias="rawValue", pattern=r"^listings/[A-Za-z0-9/_-]{1,200}$")]


class _Point(_Model):
    type: Literal["Point"]
    coordinates: Annotated[list[float], Field(min_length=2, max_length=2)]


class _ListingItem(_Model):
    id: Annotated[int, Field(gt=0)]
    slug: Annotated[str, Field(pattern=r"^[a-z0-9-]{1,300}$")]
    title: Annotated[str, Field(min_length=1, max_length=500)]
    operation: _Option
    type: _Option
    listing_status: Annotated[_Option | None, Field(alias="listingStatus")] = None
    currency: _Option | None = None
    price: Annotated[Decimal, Field(ge=0, le=100_000_000)] | None = None
    is_price_shown: Annotated[bool, Field(alias="priceExposure")] = True
    condo_fee: Annotated[Decimal | None, Field(alias="expensesPrice", ge=0, le=100_000)] = None
    bedrooms: Annotated[int, Field(ge=0)] | None = None
    bathrooms: Annotated[int, Field(ge=0)] | None = None
    covered_area: Annotated[Decimal | None, Field(alias="dimensionCovered", ge=0)] = None
    built_area: Annotated[Decimal | None, Field(alias="dimensionTotalBuilt", ge=0)] = None
    geo_label: Annotated[str, Field(alias="geoLabel", max_length=300)] = ""
    location: _Point | None = None
    photos: list[_Photo] = []


class _ListingsPage(_Model):
    data: list[dict[str, object]]
    total_items: Annotated[int, Field(alias="totalItems", ge=0)]


class _ListingsResponse(_Model):
    data: _ListingsPage


class _CachedRequest(_Model):
    u: str
    b: _ListingsResponse


def parse_listing_page(html: str) -> tuple[list[Listing], int]:
    page = _listings_page(html)
    items = (_validated_item(raw_item) for raw_item in page.data)
    listings = (_to_listing(item) for item in items if item is not None)
    return [listing for listing in listings if listing is not None], len(page.data)


def _listings_page(html: str) -> _ListingsPage:
    script = LexborHTMLParser(html).css_first(EMBEDDED_STATE_SELECTOR)
    if script is None:
        raise UnreadablePageError("the page has no embedded state")
    try:
        state = json.loads(script.text())
    except json.JSONDecodeError as error:
        raise UnreadablePageError("the embedded state is not json") from error
    if not isinstance(state, dict):
        raise UnreadablePageError("the embedded state is not an object")
    for cached in state.values():
        if isinstance(cached, dict) and LISTINGS_ENDPOINT in str(cached.get("u", "")):
            try:
                return _CachedRequest.model_validate(cached).b.data
            except ValidationError as error:
                raise UnreadablePageError("the listings response changed shape") from error
    raise UnreadablePageError("the embedded state has no listings response")


def _validated_item(raw_item: dict[str, object]) -> _ListingItem | None:
    try:
        return _ListingItem.model_validate(raw_item)
    except ValidationError:
        return None


def _to_listing(item: _ListingItem) -> Listing | None:
    neighborhood = _neighborhood_in_quito(item.geo_label)
    if not _is_available_apartment_for_rent(item) or neighborhood is None:
        return None
    try:
        return Listing(
            source=SOURCE_NAME,
            external_id=str(item.id),
            url=f"{BASE_URL}/listings/{item.slug}",
            title=without_phone_numbers(_clean_text(item.title)),
            description="",
            monthly_rent_usd=item.price if item.is_price_shown and item.price else None,
            condo_fee_usd=item.condo_fee or None,
            area_m2=_area(item),
            bedrooms=_room_count(item.bedrooms),
            bathrooms=_room_count(item.bathrooms),
            neighborhood=neighborhood or None,
            city=CITY,
            location=_location(item.location),
            image_url=_image_url(item.photos),
        )
    except InvalidListingError:
        return None


def _is_available_apartment_for_rent(item: _ListingItem) -> bool:
    is_active = item.listing_status is None or item.listing_status.value == "active"
    is_in_dollars = item.currency is None or item.currency.value == "USD"
    return (
        is_active
        and is_in_dollars
        and item.operation.value == RENT_OPERATION
        and item.type.value in APARTMENT_TYPES
    )


def _neighborhood_in_quito(geo_label: str) -> str | None:
    parts = [part.strip() for part in geo_label.split(",") if part.strip()]
    *places, city, province = ["", "", *parts]
    if [city, province] != list(QUITO_SUFFIX):
        return None
    return next((place for place in places if place), "")


def _area(item: _ListingItem) -> Decimal | None:
    for area in (item.covered_area, item.built_area):
        if area:
            plausible = plausible_apartment_area(area)
            if plausible is not None:
                return plausible
    return None


def _room_count(count: int | None) -> int | None:
    return count if count is not None and count <= MAX_ROOM_COUNT else None


def _location(point: _Point | None) -> GeoPoint | None:
    if point is None:
        return None
    longitude, latitude = point.coordinates
    try:
        return GeoPoint(latitude=latitude, longitude=longitude)
    except InvalidListingError:
        return None


def _image_url(photos: list[_Photo]) -> str | None:
    return f"{PHOTO_BASE_URL}/{photos[0].raw_value}.jpg" if photos else None


def _clean_text(text: str) -> str:
    return WHITESPACE_PATTERN.sub(" ", text).strip()
