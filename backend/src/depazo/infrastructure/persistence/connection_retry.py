import asyncio
from collections.abc import Awaitable, Callable, Sequence

import asyncpg
from sqlalchemy.exc import DBAPIError

PAUSES_BEFORE_RETRY_SECONDS: tuple[float, ...] = (5.0, 30.0)

LOST_CONNECTION_CAUSES: tuple[type[BaseException], ...] = (
    ConnectionError,
    TimeoutError,
    asyncpg.ConnectionDoesNotExistError,
)


def is_connection_lost(error: BaseException) -> bool:
    if isinstance(error, DBAPIError) and error.connection_invalidated:
        return True
    cause: BaseException | None = error
    while cause is not None:
        if isinstance(cause, LOST_CONNECTION_CAUSES):
            return True
        cause = _cause_of(cause)
    return False


def _cause_of(error: BaseException) -> BaseException | None:
    if isinstance(error, DBAPIError) and isinstance(error.orig, BaseException):
        return error.orig
    return error.__cause__ or error.__context__


async def retry_when_connection_drops[T](
    operation: Callable[[], Awaitable[T]],
    pauses: Sequence[float] = PAUSES_BEFORE_RETRY_SECONDS,
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
) -> T:
    for pause in pauses:
        try:
            return await operation()
        except Exception as error:
            if not is_connection_lost(error):
                raise
        await sleep(pause)
    return await operation()
