import json
from io import BytesIO

import httpx
import pytest
import respx
from PIL import Image

from depazo.application.ports.photo_store import PhotoStoreError
from depazo.domain.listing_reaction import ListingKey
from depazo.infrastructure.photos.supabase_photo_store import (
    MAX_PHOTO_BYTES,
    PhotoStoreNotConfiguredError,
    PhotoStoreSettings,
    SupabasePhotoStore,
    photo_store_settings_from_environment,
)

STORAGE = "https://project.supabase.co/storage/v1/object"
FACEBOOK_PHOTO = "https://scontent.fuio5-1.fna.fbcdn.net/v/photo.jpg?oe=6AFDC038"
LISTING = ListingKey("marketplace", "1637458265088103")
PHOTO_HOSTS = {"marketplace": ".fbcdn.net"}


def settings() -> PhotoStoreSettings:
    return PhotoStoreSettings.model_validate(
        {"supabase_url": "https://project.supabase.co", "supabase_secret_key": "sb_secret_test"}
    )


def a_jpeg(width: int = 1600, height: int = 1200) -> bytes:
    output = BytesIO()
    Image.new("RGB", (width, height), "teal").save(output, format="JPEG")
    return output.getvalue()


@respx.mock
async def test_keeps_a_small_webp_copy_and_returns_its_public_url() -> None:
    respx.get(FACEBOOK_PHOTO).mock(return_value=httpx.Response(200, content=a_jpeg()))
    upload = respx.post(f"{STORAGE}/listing-photos/marketplace/1637458265088103.webp").mock(
        return_value=httpx.Response(200, json={"Key": "ok"})
    )

    async with SupabasePhotoStore(settings(), PHOTO_HOSTS) as photo_store:
        kept_url = await photo_store.keep(LISTING, FACEBOOK_PHOTO)

    request = upload.calls.last.request
    with Image.open(BytesIO(request.content)) as thumbnail:
        assert (thumbnail.format, thumbnail.width) == ("WEBP", 640)
    assert request.headers["apikey"] == "sb_secret_test"
    assert request.headers["x-upsert"] == "true"
    assert kept_url == f"{STORAGE}/public/listing-photos/marketplace/1637458265088103.webp"


@pytest.mark.parametrize(
    "photo_url",
    [
        "https://evil.example.com/photo.jpg",
        "http://scontent.fuio5-1.fna.fbcdn.net/photo.jpg",
        "https://scontent.fbcdn.net.evil.example.com/photo.jpg",
    ],
)
async def test_refuses_to_download_from_hosts_outside_the_allowlist(photo_url: str) -> None:
    async with SupabasePhotoStore(settings(), PHOTO_HOSTS) as photo_store:
        with pytest.raises(PhotoStoreError):
            await photo_store.keep(LISTING, photo_url)


@respx.mock
async def test_refuses_photos_larger_than_the_limit() -> None:
    respx.get(FACEBOOK_PHOTO).mock(
        return_value=httpx.Response(200, content=b"x" * (MAX_PHOTO_BYTES + 1))
    )

    async with SupabasePhotoStore(settings(), PHOTO_HOSTS) as photo_store:
        with pytest.raises(PhotoStoreError, match="too large"):
            await photo_store.keep(LISTING, FACEBOOK_PHOTO)


@respx.mock
async def test_refuses_content_that_is_not_an_image() -> None:
    respx.get(FACEBOOK_PHOTO).mock(return_value=httpx.Response(200, content=b"<html></html>"))

    async with SupabasePhotoStore(settings(), PHOTO_HOSTS) as photo_store:
        with pytest.raises(PhotoStoreError, match="readable image"):
            await photo_store.keep(LISTING, FACEBOOK_PHOTO)


@respx.mock
async def test_reports_an_expired_photo_url() -> None:
    respx.get(FACEBOOK_PHOTO).mock(return_value=httpx.Response(403))

    async with SupabasePhotoStore(settings(), PHOTO_HOSTS) as photo_store:
        with pytest.raises(PhotoStoreError, match="403"):
            await photo_store.keep(LISTING, FACEBOOK_PHOTO)


async def test_refuses_listing_ids_that_could_escape_the_folder() -> None:
    async with SupabasePhotoStore(settings(), PHOTO_HOSTS) as photo_store:
        with pytest.raises(PhotoStoreError):
            await photo_store.keep(ListingKey("marketplace", "../secrets"), FACEBOOK_PHOTO)


@respx.mock
async def test_discards_photos_by_their_paths() -> None:
    route = respx.delete(f"{STORAGE}/listing-photos").mock(
        return_value=httpx.Response(200, json=[])
    )

    async with SupabasePhotoStore(settings(), PHOTO_HOSTS) as photo_store:
        await photo_store.discard([LISTING])

    assert json.loads(route.calls.last.request.content) == {
        "prefixes": ["marketplace/1637458265088103.webp"]
    }


@respx.mock
async def test_lists_the_listings_that_have_a_kept_photo() -> None:
    respx.post(f"{STORAGE}/list/listing-photos").mock(
        return_value=httpx.Response(
            200, json=[{"name": "1637458265088103.webp", "id": "a"}, {"name": "notes.txt"}]
        )
    )

    async with SupabasePhotoStore(settings(), PHOTO_HOSTS) as photo_store:
        keys = await photo_store.stored_keys("marketplace")

    assert keys == [LISTING]


@respx.mock
async def test_reports_storage_errors() -> None:
    respx.delete(f"{STORAGE}/listing-photos").mock(return_value=httpx.Response(401))

    async with SupabasePhotoStore(settings(), PHOTO_HOSTS) as photo_store:
        with pytest.raises(PhotoStoreError, match="401"):
            await photo_store.discard([LISTING])


def test_needs_the_secret_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DEPAZO_SUPABASE_URL", "https://project.supabase.co")
    monkeypatch.delenv("DEPAZO_SUPABASE_SECRET_KEY", raising=False)

    with pytest.raises(PhotoStoreNotConfiguredError):
        photo_store_settings_from_environment()
