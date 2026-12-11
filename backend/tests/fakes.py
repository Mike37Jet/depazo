from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Self
from uuid import UUID

from depazo.application.dto.listing_alert import ListingAlert
from depazo.application.ports.photo_store import PhotoStoreError
from depazo.application.ports.push_sender import PushDelivery, PushMessage
from depazo.domain.listing import Listing
from depazo.domain.listing_reaction import ListingKey, Reaction
from depazo.domain.push_subscription import PushSubscription
from depazo.domain.search_profile import SearchProfile

SourceAndId = tuple[str, str]


class InMemoryListingRepository:
    def __init__(self) -> None:
        self.saved: dict[SourceAndId, tuple[Listing, datetime]] = {}
        self.price_history: list[tuple[Listing, datetime]] = []
        self.retired: set[SourceAndId] = set()
        self.saved_by_users: set[SourceAndId] = set()

    async def find(self, source: str, external_id: str) -> Listing | None:
        stored = self.saved.get((source, external_id))
        return stored[0] if stored is not None else None

    async def save(self, listing: Listing, seen_at: datetime) -> None:
        self.saved[(listing.source, listing.external_id)] = (listing, seen_at)
        self.retired.discard((listing.source, listing.external_id))

    async def record_price(self, listing: Listing, observed_at: datetime) -> None:
        self.price_history.append((listing, observed_at))

    async def list_active(self) -> Sequence[Listing]:
        return [listing for key, (listing, _) in self.saved.items() if key not in self.retired]

    async def retire_unseen(self, source: str, seen_before: datetime) -> Sequence[ListingKey]:
        unseen = sorted(
            key
            for key, (listing, seen_at) in self.saved.items()
            if listing.source == source and seen_at < seen_before and key not in self.retired
        )
        self.retired |= set(unseen)
        return [ListingKey(source=source, external_id=external_id) for _, external_id in unseen]

    async def retire(self, keys: Sequence[ListingKey]) -> Sequence[ListingKey]:
        active = [key for key in keys if self._is_active((key.source, key.external_id))]
        self.retired |= {(key.source, key.external_id) for key in active}
        return active

    async def mark_seen(self, keys: Sequence[ListingKey], seen_at: datetime) -> int:
        seen = [(key.source, key.external_id) for key in keys]
        active = [key for key in seen if self._is_active(key)]
        for key in active:
            self.saved[key] = (self.saved[key][0], seen_at)
        return len(active)

    async def list_due_for_verification(
        self, source: str, seen_before: datetime, limit: int
    ) -> Sequence[Listing]:
        due = [
            (key not in self.saved_by_users, seen_at, listing)
            for key, (listing, seen_at) in self.saved.items()
            if listing.source == source and seen_at < seen_before and self._is_active(key)
        ]
        due.sort(key=lambda entry: (entry[0], entry[1]))
        return [listing for _, _, listing in due[:limit]]

    def _is_active(self, key: SourceAndId) -> bool:
        return key in self.saved and key not in self.retired


class InMemoryPhotoStore:
    def __init__(
        self,
        stored: set[ListingKey] | None = None,
        is_down: bool = False,
        unreadable_urls: frozenset[str] = frozenset(),
    ) -> None:
        self.stored = stored if stored is not None else set()
        self.downloaded_urls: list[str] = []
        self._is_down = is_down
        self._unreadable_urls = unreadable_urls

    def stored_url(self, key: ListingKey) -> str:
        return f"https://storage.example.com/{key.source}/{key.external_id}.webp"

    async def keep(self, key: ListingKey, source_url: str) -> str:
        if self._is_down or source_url in self._unreadable_urls:
            raise PhotoStoreError("photo store is down")
        self.downloaded_urls.append(source_url)
        self.stored.add(key)
        return self.stored_url(key)

    async def discard(self, keys: Sequence[ListingKey]) -> None:
        if self._is_down:
            raise PhotoStoreError("photo store is down")
        self.stored -= set(keys)

    async def stored_keys(self, source: str) -> Sequence[ListingKey]:
        return sorted(
            (key for key in self.stored if key.source == source), key=lambda key: key.external_id
        )


class InMemorySearchProfileRepository:
    def __init__(self) -> None:
        self.saved: dict[UUID, SearchProfile] = {}

    async def find_for_user(self, user_id: UUID) -> SearchProfile | None:
        return self.saved.get(user_id)

    async def list_all(self) -> Sequence[tuple[UUID, SearchProfile]]:
        return list(self.saved.items())

    async def save_for_user(
        self, user_id: UUID, profile: SearchProfile, saved_at: datetime
    ) -> None:
        self.saved[user_id] = profile


class InMemoryListingReactionRepository:
    def __init__(self, listings: InMemoryListingRepository) -> None:
        self._listings = listings
        self.saved: dict[tuple[UUID, ListingKey], Reaction] = {}

    async def reactions_for_user(self, user_id: UUID) -> Mapping[ListingKey, Reaction]:
        return {key: reaction for (owner, key), reaction in self.saved.items() if owner == user_id}

    async def react(
        self, user_id: UUID, key: ListingKey, reaction: Reaction, reacted_at: datetime
    ) -> bool:
        if await self._listings.find(key.source, key.external_id) is None:
            return False
        self.saved[(user_id, key)] = reaction
        self._remember_saved_listings()
        return True

    async def clear(self, user_id: UUID, key: ListingKey) -> None:
        self.saved.pop((user_id, key), None)
        self._remember_saved_listings()

    def _remember_saved_listings(self) -> None:
        self._listings.saved_by_users = {
            (key.source, key.external_id)
            for (_, key), reaction in self.saved.items()
            if reaction is Reaction.SAVED
        }


class InMemoryPushSubscriptionRepository:
    def __init__(self) -> None:
        self.saved: dict[str, tuple[UUID, PushSubscription]] = {}

    async def save_for_user(
        self, user_id: UUID, subscription: PushSubscription, saved_at: datetime
    ) -> None:
        self.saved[subscription.endpoint] = (user_id, subscription)

    async def remove_for_user(self, user_id: UUID, endpoint: str) -> None:
        stored = self.saved.get(endpoint)
        if stored is not None and stored[0] == user_id:
            del self.saved[endpoint]

    async def list_for_user(self, user_id: UUID) -> Sequence[PushSubscription]:
        return [subscription for owner, subscription in self.saved.values() if owner == user_id]

    async def remove(self, endpoint: str) -> None:
        self.saved.pop(endpoint, None)


class InMemoryUnitOfWork:
    def __init__(
        self,
        repository: InMemoryListingRepository | None = None,
        search_profiles: InMemorySearchProfileRepository | None = None,
    ) -> None:
        self._repository = repository or InMemoryListingRepository()
        self._search_profiles = search_profiles or InMemorySearchProfileRepository()
        self._listing_reactions = InMemoryListingReactionRepository(self._repository)
        self._push_subscriptions = InMemoryPushSubscriptionRepository()
        self.committed = False

    @property
    def listings(self) -> InMemoryListingRepository:
        return self._repository

    @property
    def listing_reactions(self) -> InMemoryListingReactionRepository:
        return self._listing_reactions

    @property
    def push_subscriptions(self) -> InMemoryPushSubscriptionRepository:
        return self._push_subscriptions

    @property
    def search_profiles(self) -> InMemorySearchProfileRepository:
        return self._search_profiles

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *exc_info: object) -> None:
        return None

    async def commit(self) -> None:
        self.committed = True


class RecordingNotifier:
    def __init__(self) -> None:
        self.batches: list[list[ListingAlert]] = []

    async def send_alerts(self, alerts: Sequence[ListingAlert]) -> None:
        self.batches.append(list(alerts))


class RecordingPushSender:
    def __init__(self, gone_endpoints: frozenset[str] = frozenset()) -> None:
        self.sent: list[tuple[PushSubscription, PushMessage]] = []
        self._gone_endpoints = gone_endpoints

    async def send(self, subscription: PushSubscription, message: PushMessage) -> PushDelivery:
        if subscription.endpoint in self._gone_endpoints:
            return PushDelivery.GONE
        self.sent.append((subscription, message))
        return PushDelivery.DELIVERED
