import asyncpg
import pytest
from sqlalchemy.exc import DBAPIError

from depazo.infrastructure.persistence.connection_retry import (
    is_connection_lost,
    retry_when_connection_drops,
)


class FlakyOperation:
    def __init__(self, failures: list[Exception]) -> None:
        self._failures = failures
        self.calls = 0

    async def __call__(self) -> str:
        self.calls += 1
        if self._failures:
            raise self._failures.pop(0)
        return "saved"


async def no_pause(_seconds: float) -> None:
    return None


def dropped_connection() -> DBAPIError:
    try:
        raise ConnectionResetError(54, "Connection reset by peer")
    except ConnectionResetError as reset:
        try:
            raise asyncpg.ConnectionDoesNotExistError("connection was closed") from reset
        except asyncpg.ConnectionDoesNotExistError as closed:
            return DBAPIError("SELECT 1", None, closed)


def test_a_reset_connection_counts_as_lost() -> None:
    assert is_connection_lost(dropped_connection())


def test_a_query_error_does_not_count_as_lost() -> None:
    assert not is_connection_lost(DBAPIError("SELECT 1", None, ValueError("syntax error")))


async def test_retries_until_the_connection_comes_back() -> None:
    operation = FlakyOperation([dropped_connection(), dropped_connection()])

    result = await retry_when_connection_drops(operation, pauses=(1.0, 1.0), sleep=no_pause)

    assert result == "saved"
    assert operation.calls == 3


async def test_gives_up_after_the_last_attempt() -> None:
    operation = FlakyOperation([dropped_connection(), dropped_connection()])

    with pytest.raises(DBAPIError):
        await retry_when_connection_drops(operation, pauses=(1.0,), sleep=no_pause)

    assert operation.calls == 2


async def test_does_not_retry_errors_that_are_not_about_the_connection() -> None:
    operation = FlakyOperation([ValueError("bad listing")])

    with pytest.raises(ValueError, match="bad listing"):
        await retry_when_connection_drops(operation, pauses=(1.0,), sleep=no_pause)

    assert operation.calls == 1
