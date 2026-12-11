from decimal import Decimal
from typing import Any
from uuid import uuid4

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from tests.integration.api.api_helpers import REQUESTS_PER_WINDOW, authorized, save_listings

PROFILE = {
    "max_monthly_cost_usd": 900,
    "min_bedrooms": 2,
    "preferred_neighborhoods": ["La Carolina"],
    "min_score": 0,
}


async def test_health_needs_no_token(client: httpx.AsyncClient) -> None:
    response = await client.get("/health")

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"


@pytest.mark.parametrize(
    "headers",
    [{}, {"Authorization": "Bearer not-a-token"}, {"Authorization": "Basic dXNlcjpwYXNz"}],
    ids=["missing", "malformed", "wrong-scheme"],
)
async def test_rejects_requests_without_a_valid_token(
    client: httpx.AsyncClient, headers: dict[str, str]
) -> None:
    response = await client.get("/me/search-profile", headers=headers)

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


async def test_reports_a_missing_profile(client: httpx.AsyncClient) -> None:
    response = await client.get("/me/search-profile", headers=authorized(uuid4()))

    assert response.status_code == 404


async def test_saves_and_reads_back_the_search_profile(client: httpx.AsyncClient) -> None:
    headers = authorized(uuid4())

    saved = await client.put(
        "/me/search-profile", json={**PROFILE, "max_bedrooms": 3}, headers=headers
    )
    read = await client.get("/me/search-profile", headers=headers)

    assert saved.status_code == 200
    assert read.json() == saved.json()
    assert read.json()["max_bedrooms"] == 3
    assert read.json()["max_monthly_cost_usd"] == 900
    assert read.json()["preferred_neighborhoods"] == ["La Carolina"]


async def test_one_user_cannot_read_or_overwrite_another_users_profile(
    client: httpx.AsyncClient,
) -> None:
    owner, intruder = authorized(uuid4()), authorized(uuid4())
    await client.put("/me/search-profile", json=PROFILE, headers=owner)

    intruder_read = await client.get("/me/search-profile", headers=intruder)
    intruder_matches = await client.get("/me/matches", headers=intruder)
    await client.put(
        "/me/search-profile", json={**PROFILE, "max_monthly_cost_usd": 5000}, headers=intruder
    )
    owner_read = await client.get("/me/search-profile", headers=owner)

    assert intruder_read.status_code == 404
    assert intruder_matches.status_code == 404
    assert owner_read.json()["max_monthly_cost_usd"] == 900


async def test_ranks_saved_listings_against_the_users_profile(
    client: httpx.AsyncClient, session_factory: async_sessionmaker[AsyncSession]
) -> None:
    await save_listings(
        session_factory,
        {"external_id": "cheap", "monthly_rent_usd": Decimal(600), "condo_fee_usd": Decimal(50)},
        {"external_id": "pricey", "monthly_rent_usd": Decimal(820), "condo_fee_usd": Decimal(60)},
        {"external_id": "too-expensive", "monthly_rent_usd": Decimal(1500)},
    )
    headers = authorized(uuid4())
    await client.put("/me/search-profile", json=PROFILE, headers=headers)

    response = await client.get("/me/matches", params={"limit": 5}, headers=headers)

    body = response.json()
    assert response.status_code == 200
    assert [match["listing"]["external_id"] for match in body["matches"]] == ["cheap", "pricey"]
    assert body["match_count"] == 2
    assert body["evaluated_count"] == 3
    assert body["rejected_count"] == 1
    assert {item["criterion"] for item in body["matches"][0]["breakdown"]} >= {"price"}


async def test_limits_the_number_of_matches_returned(
    client: httpx.AsyncClient, session_factory: async_sessionmaker[AsyncSession]
) -> None:
    await save_listings(session_factory, *({"external_id": f"listing-{n}"} for n in range(3)))
    headers = authorized(uuid4())
    await client.put("/me/search-profile", json=PROFILE, headers=headers)

    response = await client.get("/me/matches", params={"limit": 2}, headers=headers)

    assert len(response.json()["matches"]) == 2
    assert response.json()["match_count"] == 3


@pytest.mark.parametrize(
    "body",
    [
        {**PROFILE, "is_admin": True},
        {**PROFILE, "max_monthly_cost_usd": -1},
        {**PROFILE, "preferred_neighborhoods": ["x" * 121]},
        {**PROFILE, "min_monthly_cost_usd": 1000},
    ],
    ids=["extra-field", "negative-budget", "long-neighborhood", "min-above-max"],
)
async def test_rejects_invalid_profiles(client: httpx.AsyncClient, body: dict[str, Any]) -> None:
    response = await client.put("/me/search-profile", json=body, headers=authorized(uuid4()))

    assert response.status_code == 422


async def test_validation_errors_do_not_echo_the_submitted_input(
    client: httpx.AsyncClient,
) -> None:
    submitted_value = "<script>alert(1)</script>"

    response = await client.put(
        "/me/search-profile",
        json={**PROFILE, "max_monthly_cost_usd": submitted_value},
        headers=authorized(uuid4()),
    )

    assert response.status_code == 422
    assert submitted_value not in response.text


async def test_rejects_match_pages_above_the_maximum(client: httpx.AsyncClient) -> None:
    response = await client.get("/me/matches", params={"limit": 101}, headers=authorized(uuid4()))

    assert response.status_code == 422


async def test_throttles_each_user_separately(client: httpx.AsyncClient) -> None:
    busy, quiet = authorized(uuid4()), authorized(uuid4())
    for _ in range(REQUESTS_PER_WINDOW):
        await client.get("/me/search-profile", headers=busy)

    throttled = await client.get("/me/search-profile", headers=busy)
    other = await client.get("/me/search-profile", headers=quiet)

    assert throttled.status_code == 429
    assert throttled.headers["retry-after"] == "60"
    assert other.status_code == 404


async def test_rejects_bodies_larger_than_the_limit(client: httpx.AsyncClient) -> None:
    oversized = {**PROFILE, "excluded_neighborhoods": ["x" * 100] * 200}

    response = await client.put("/me/search-profile", json=oversized, headers=authorized(uuid4()))

    assert response.status_code == 413


async def test_hides_the_api_schema_unless_published(client: httpx.AsyncClient) -> None:
    schema = await client.get("/openapi.json")
    docs = await client.get("/docs")

    assert schema.status_code == 404
    assert docs.status_code == 404


async def test_saves_and_discards_listings_for_the_user(
    client: httpx.AsyncClient, session_factory: async_sessionmaker[AsyncSession]
) -> None:
    await save_listings(session_factory, {"external_id": "keep"}, {"external_id": "drop"})
    headers = authorized(uuid4())
    await client.put("/me/search-profile", json=PROFILE, headers=headers)

    saved = await client.put(
        "/me/listings/test-source/keep/reaction", json={"reaction": "saved"}, headers=headers
    )
    discarded = await client.put(
        "/me/listings/test-source/drop/reaction", json={"reaction": "discarded"}, headers=headers
    )
    matches = (await client.get("/me/matches", headers=headers)).json()
    saved_listings = (await client.get("/me/saved-listings", headers=headers)).json()

    assert saved.status_code == discarded.status_code == 204
    assert [match["listing"]["external_id"] for match in matches["matches"]] == ["keep"]
    assert matches["matches"][0]["is_saved"] is True
    assert matches["discarded_count"] == 1
    assert [match["listing"]["external_id"] for match in saved_listings["matches"]] == ["keep"]


async def test_undoing_a_discard_brings_the_listing_back(
    client: httpx.AsyncClient, session_factory: async_sessionmaker[AsyncSession]
) -> None:
    await save_listings(session_factory, {"external_id": "drop"})
    headers = authorized(uuid4())
    await client.put("/me/search-profile", json=PROFILE, headers=headers)
    url = "/me/listings/test-source/drop/reaction"
    await client.put(url, json={"reaction": "discarded"}, headers=headers)

    cleared = await client.delete(url, headers=headers)
    matches = (await client.get("/me/matches", headers=headers)).json()

    assert cleared.status_code == 204
    assert matches["discarded_count"] == 0
    assert len(matches["matches"]) == 1


async def test_one_user_cannot_see_or_change_another_users_reactions(
    client: httpx.AsyncClient, session_factory: async_sessionmaker[AsyncSession]
) -> None:
    await save_listings(session_factory, {"external_id": "shared"})
    owner, intruder = authorized(uuid4()), authorized(uuid4())
    for headers in (owner, intruder):
        await client.put("/me/search-profile", json=PROFILE, headers=headers)
    url = "/me/listings/test-source/shared/reaction"
    await client.put(url, json={"reaction": "saved"}, headers=owner)

    await client.delete(url, headers=intruder)
    intruder_saved = (await client.get("/me/saved-listings", headers=intruder)).json()
    intruder_matches = (await client.get("/me/matches", headers=intruder)).json()
    owner_saved = (await client.get("/me/saved-listings", headers=owner)).json()

    assert intruder_saved["matches"] == []
    assert intruder_matches["matches"][0]["is_saved"] is False
    assert len(owner_saved["matches"]) == 1


async def test_reports_reactions_to_unknown_listings(client: httpx.AsyncClient) -> None:
    response = await client.put(
        "/me/listings/test-source/missing/reaction",
        json={"reaction": "saved"},
        headers=authorized(uuid4()),
    )

    assert response.status_code == 404


@pytest.mark.parametrize(
    "body", [{"reaction": "loved"}, {"reaction": "saved", "note": "x"}], ids=["unknown", "extra"]
)
async def test_rejects_invalid_reactions(client: httpx.AsyncClient, body: dict[str, Any]) -> None:
    response = await client.put(
        "/me/listings/test-source/listing-1/reaction", json=body, headers=authorized(uuid4())
    )

    assert response.status_code == 422


async def test_reactions_need_a_token(client: httpx.AsyncClient) -> None:
    response = await client.put(
        "/me/listings/test-source/listing-1/reaction", json={"reaction": "saved"}
    )

    assert response.status_code == 401


async def test_previews_a_draft_search_without_saving_it(
    client: httpx.AsyncClient, session_factory: async_sessionmaker[AsyncSession]
) -> None:
    await save_listings(
        session_factory,
        {"external_id": "cheap", "monthly_rent_usd": Decimal(600), "condo_fee_usd": None},
        {"external_id": "over", "monthly_rent_usd": Decimal(950), "condo_fee_usd": None},
    )
    headers = authorized(uuid4())

    response = await client.post("/me/search-profile/preview", json=PROFILE, headers=headers)
    saved_profile = await client.get("/me/search-profile", headers=headers)

    body = response.json()
    assert response.status_code == 200
    assert body["match_count"] == 1
    assert body["monthly_costs_usd"] == [600, 950]
    assert body["suggestions"] == [
        {"relaxation": "raise_max_cost", "gained_count": 1, "max_monthly_cost_usd": 950}
    ]
    assert saved_profile.status_code == 404


async def test_preview_leaves_out_the_listings_the_user_discarded(
    client: httpx.AsyncClient, session_factory: async_sessionmaker[AsyncSession]
) -> None:
    await save_listings(session_factory, {"external_id": "keep"}, {"external_id": "drop"})
    owner = authorized(uuid4())
    other_user = authorized(uuid4())
    await client.put("/me/search-profile", json=PROFILE, headers=owner)
    await client.put(
        "/me/listings/test-source/drop/reaction", json={"reaction": "discarded"}, headers=owner
    )

    owner_preview = await client.post("/me/search-profile/preview", json=PROFILE, headers=owner)
    other_preview = await client.post(
        "/me/search-profile/preview", json=PROFILE, headers=other_user
    )

    assert owner_preview.json()["match_count"] == 1
    assert other_preview.json()["match_count"] == 2


async def test_preview_rejects_invalid_drafts_and_needs_a_token(client: httpx.AsyncClient) -> None:
    invalid = await client.post(
        "/me/search-profile/preview",
        json={**PROFILE, "min_bedrooms": 3, "max_bedrooms": 1},
        headers=authorized(uuid4()),
    )
    anonymous = await client.post("/me/search-profile/preview", json=PROFILE)

    assert invalid.status_code == 422
    assert anonymous.status_code == 401
