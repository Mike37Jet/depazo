from dataclasses import dataclass
from enum import StrEnum

from depazo.domain.listing_reaction import ListingKey


class ListingStatus(StrEnum):
    PUBLISHED = "published"
    OFFLINE = "offline"
    UNRECOGNIZED = "unrecognized"


@dataclass(frozen=True, slots=True)
class VerifiedListing:
    key: ListingKey
    status: ListingStatus
