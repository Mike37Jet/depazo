import asyncio
import re
from collections.abc import Mapping, Sequence
from typing import Annotated, Self
from urllib.parse import urlsplit

import httpx
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    SecretStr,
    TypeAdapter,
    ValidationError,
    field_validator,
)
from pydantic_settings import BaseSettings, SettingsConfigDict

from depazo.application.ports.photo_store import PhotoStoreError
from depazo.domain.listing_reaction import ListingKey
from depazo.infrastructure.photos.thumbnail import UnreadablePhotoError, webp_thumbnail

STORAGE_PATH = "/storage/v1/object"
PHOTO_EXTENSION = ".webp"
MAX_PHOTO_BYTES = 5 * 1024 * 1024
LIST_PAGE_SIZE = 1000
DISCARD_BATCH_SIZE = 500
CACHE_CONTROL = "max-age=604800"
FIRST_ERROR_STATUS = 400
SAFE_EXTERNAL_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


class PhotoStoreNotConfiguredError(ValueError):
    pass


class StoredObject(BaseModel):
    model_config = ConfigDict(extra="ignore")

    name: Annotated[str, Field(max_length=200)]


STORED_OBJECTS = TypeAdapter(list[StoredObject])


class PhotoStoreSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="DEPAZO_", extra="ignore")

    supabase_url: HttpUrl
    supabase_secret_key: SecretStr
    photo_bucket: Annotated[str, Field(pattern=r"^[a-z0-9-]{3,63}$")] = "listing-photos"

    @field_validator("supabase_url")
    @classmethod
    def require_https_origin(cls, url: HttpUrl) -> HttpUrl:
        if url.scheme != "https" or url.path not in (None, "", "/") or url.query:
            raise ValueError("supabase url must be an https origin without path or query")
        return url

    @property
    def storage_url(self) -> str:
        return f"{str(self.supabase_url).rstrip('/')}{STORAGE_PATH}"


def photo_store_settings_from_environment() -> PhotoStoreSettings:
    try:
        return PhotoStoreSettings()  # type: ignore[call-arg]
    except ValidationError as error:
        raise PhotoStoreNotConfiguredError(
            "set DEPAZO_SUPABASE_URL and DEPAZO_SUPABASE_SECRET_KEY to keep photos"
        ) from error


class SupabasePhotoStore:
    def __init__(
        self,
        settings: PhotoStoreSettings,
        photo_host_suffixes: Mapping[str, str],
        timeout_seconds: float = 15.0,
    ) -> None:
        self._settings = settings
        self._photo_host_suffixes = photo_host_suffixes
        self._client = httpx.AsyncClient(timeout=timeout_seconds, follow_redirects=False)

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *exc_info: object) -> None:
        await self._client.aclose()

    def stored_url(self, key: ListingKey) -> str:
        return f"{self._settings.storage_url}/public/{self._settings.photo_bucket}/{_path_of(key)}"

    async def keep(self, key: ListingKey, source_url: str) -> str:
        path = _path_of(key)
        photo = await self._download(key.source, source_url)
        try:
            thumbnail = await asyncio.to_thread(webp_thumbnail, photo)
        except UnreadablePhotoError as error:
            raise PhotoStoreError(str(error)) from error
        await self._send(
            "POST",
            f"{self._bucket_url()}/{path}",
            content=thumbnail,
            headers={
                "Content-Type": "image/webp",
                "Cache-Control": CACHE_CONTROL,
                "x-upsert": "true",
            },
        )
        return self.stored_url(key)

    async def discard(self, keys: Sequence[ListingKey]) -> None:
        paths = [_path_of(key) for key in keys]
        for start in range(0, len(paths), DISCARD_BATCH_SIZE):
            await self._send(
                "DELETE",
                self._bucket_url(),
                json={"prefixes": paths[start : start + DISCARD_BATCH_SIZE]},
            )

    async def stored_keys(self, source: str) -> Sequence[ListingKey]:
        keys: list[ListingKey] = []
        offset = 0
        while True:
            response = await self._send(
                "POST",
                f"{self._settings.storage_url}/list/{self._settings.photo_bucket}",
                json={"prefix": source, "limit": LIST_PAGE_SIZE, "offset": offset},
            )
            names = _object_names(response)
            keys += [
                ListingKey(source=source, external_id=name.removesuffix(PHOTO_EXTENSION))
                for name in names
                if name.endswith(PHOTO_EXTENSION)
            ]
            if len(names) < LIST_PAGE_SIZE:
                return keys
            offset += LIST_PAGE_SIZE

    async def _download(self, source: str, source_url: str) -> bytes:
        if not self._is_allowed_photo_url(source, source_url):
            raise PhotoStoreError(f"{source} photos are not downloaded from that host")
        try:
            async with self._client.stream("GET", source_url) as response:
                if response.status_code >= FIRST_ERROR_STATUS:
                    raise PhotoStoreError(f"photo host answered {response.status_code}")
                photo = bytearray()
                async for chunk in response.aiter_bytes():
                    photo += chunk
                    if len(photo) > MAX_PHOTO_BYTES:
                        raise PhotoStoreError("the photo is too large")
        except httpx.HTTPError as error:
            raise PhotoStoreError("cannot download the photo") from error
        return bytes(photo)

    def _is_allowed_photo_url(self, source: str, url: str) -> bool:
        host_suffix = self._photo_host_suffixes.get(source)
        parts = urlsplit(url)
        return (
            host_suffix is not None
            and parts.scheme == "https"
            and parts.port is None
            and (parts.hostname or "").endswith(host_suffix)
        )

    def _bucket_url(self) -> str:
        return f"{self._settings.storage_url}/{self._settings.photo_bucket}"

    async def _send(
        self,
        method: str,
        url: str,
        *,
        content: bytes | None = None,
        json: object = None,
        headers: Mapping[str, str] | None = None,
    ) -> httpx.Response:
        secret_key = self._settings.supabase_secret_key.get_secret_value()
        try:
            response = await self._client.request(
                method,
                url,
                content=content,
                json=json,
                headers={
                    "apikey": secret_key,
                    "Authorization": f"Bearer {secret_key}",
                    **(headers or {}),
                },
            )
        except httpx.HTTPError as error:
            raise PhotoStoreError("cannot reach supabase storage") from error
        if response.status_code >= FIRST_ERROR_STATUS:
            raise PhotoStoreError(f"supabase storage answered {response.status_code}")
        return response


def _path_of(key: ListingKey) -> str:
    if not SAFE_EXTERNAL_ID.fullmatch(key.external_id) or not SAFE_EXTERNAL_ID.fullmatch(
        key.source
    ):
        raise PhotoStoreError("listing key cannot name a photo")
    return f"{key.source}/{key.external_id}{PHOTO_EXTENSION}"


def _object_names(response: httpx.Response) -> list[str]:
    try:
        objects = STORED_OBJECTS.validate_json(response.content)
    except ValidationError as error:
        raise PhotoStoreError("supabase storage sent an unreadable listing") from error
    return [stored_object.name for stored_object in objects]
