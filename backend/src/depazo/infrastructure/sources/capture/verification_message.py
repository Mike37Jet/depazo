from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from pydantic.alias_generators import to_camel

from depazo.domain.listing_reaction import ListingKey
from depazo.domain.listing_verification import ListingStatus, VerifiedListing
from depazo.infrastructure.sources.capture.capture_file import CAPTURE_MESSAGE_SOURCE

VERIFICATION_FORMAT = "depazo.verification"
MAX_VERIFIED_LISTINGS = 20
MAX_REQUESTED_VERIFICATIONS = 5


class VerifiedListingRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, alias_generator=to_camel)

    external_id: Annotated[str, Field(pattern=r"^[\w-]{1,64}$")]
    status: ListingStatus


class VerificationMessage(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, alias_generator=to_camel)

    format: Literal["depazo.verification"]
    version: Literal[1]
    results: Annotated[list[VerifiedListingRecord], Field(max_length=MAX_VERIFIED_LISTINGS)]
    limit: Annotated[int, Field(ge=0, le=MAX_REQUESTED_VERIFICATIONS)]

    @property
    def source(self) -> str:
        return CAPTURE_MESSAGE_SOURCE

    def verified_listings(self) -> tuple[VerifiedListing, ...]:
        return tuple(
            VerifiedListing(ListingKey(self.source, record.external_id), record.status)
            for record in self.results
        )


def read_verification_message(content: bytes) -> VerificationMessage | None:
    try:
        return VerificationMessage.model_validate_json(content)
    except ValidationError:
        return None
