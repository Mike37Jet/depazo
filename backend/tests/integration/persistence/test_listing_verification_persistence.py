from datetime import UTC, datetime, timedelta
from uuid import uuid4

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from depazo.domain.listing_reaction import ListingKey, Reaction
from depazo.infrastructure.persistence.unit_of_work import SqlAlchemyUnitOfWork
from tests.builders import a_listing

NOW = datetime(2026, 12, 10, 12, 0, tzinfo=UTC)
CUTOFF = NOW - timedelta(days=1)

SessionFactory = async_sessionmaker[AsyncSession]


def plusvalia(external_id: str) -> ListingKey:
    return ListingKey(source="plusvalia", external_id=external_id)


async def save_seen(session_factory: SessionFactory, *seen: tuple[str, datetime]) -> None:
    async with SqlAlchemyUnitOfWork(session_factory) as unit_of_work:
        for external_id, seen_at in seen:
            await unit_of_work.listings.save(
                a_listing(source="plusvalia", external_id=external_id), seen_at
            )
        await unit_of_work.commit()


async def test_retires_only_the_given_active_listings(session_factory: SessionFactory) -> None:
    await save_seen(session_factory, ("gone", NOW), ("kept", NOW))

    async with SqlAlchemyUnitOfWork(session_factory) as unit_of_work:
        retired = await unit_of_work.listings.retire([plusvalia("gone"), plusvalia("missing")])
        retired_again = await unit_of_work.listings.retire([plusvalia("gone")])
        await unit_of_work.commit()
    async with SqlAlchemyUnitOfWork(session_factory) as unit_of_work:
        active = await unit_of_work.listings.list_active()

    assert retired == [plusvalia("gone")]
    assert retired_again == []
    assert [listing.external_id for listing in active] == ["kept"]


async def test_marking_as_seen_keeps_a_listing_out_of_the_due_list(
    session_factory: SessionFactory,
) -> None:
    await save_seen(session_factory, ("listed", NOW - timedelta(days=3)))

    async with SqlAlchemyUnitOfWork(session_factory) as unit_of_work:
        confirmed = await unit_of_work.listings.mark_seen([plusvalia("listed")], NOW)
        await unit_of_work.commit()
    async with SqlAlchemyUnitOfWork(session_factory) as unit_of_work:
        due = await unit_of_work.listings.list_due_for_verification("plusvalia", CUTOFF, 5)

    assert confirmed == 1
    assert due == []


async def test_lists_saved_listings_first_then_the_longest_unseen(
    session_factory: SessionFactory,
) -> None:
    await save_seen(
        session_factory,
        ("oldest", NOW - timedelta(days=9)),
        ("older", NOW - timedelta(days=5)),
        ("favorite", NOW - timedelta(days=2)),
        ("fresh", NOW - timedelta(hours=2)),
    )
    async with SqlAlchemyUnitOfWork(session_factory) as unit_of_work:
        await unit_of_work.listing_reactions.react(
            uuid4(), plusvalia("favorite"), Reaction.SAVED, NOW
        )
        await unit_of_work.listing_reactions.react(
            uuid4(), plusvalia("oldest"), Reaction.DISCARDED, NOW
        )
        await unit_of_work.commit()

    async with SqlAlchemyUnitOfWork(session_factory) as unit_of_work:
        due = await unit_of_work.listings.list_due_for_verification("plusvalia", CUTOFF, 3)

    assert [listing.external_id for listing in due] == ["favorite", "oldest", "older"]
