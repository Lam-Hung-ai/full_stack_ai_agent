"""Work that runs after a request has committed, outside the request.

`spawn` keeps a reference to the task (an unreferenced task may be garbage
collected mid-run) and logs a failure instead of losing it; the app's
lifespan calls `drain` on shutdown so the work is not cut off. For short work
only (naming a chat): a turn has its own runner.
"""

import asyncio
import logging
from collections.abc import Coroutine
from typing import Any

logger = logging.getLogger(__name__)

_pending: set[asyncio.Task[Any]] = set()


def spawn(work: Coroutine[Any, Any, Any], *, name: str | None = None) -> None:
    task = asyncio.create_task(work, name=name)
    _pending.add(task)
    task.add_done_callback(_done)


def _done(task: asyncio.Task[Any]) -> None:
    _pending.discard(task)
    if task.cancelled():
        return
    if (error := task.exception()) is not None:
        logger.error(
            "background.task_failed",
            extra={"fields": {"task": task.get_name()}},
            exc_info=error,
        )


async def drain(timeout: float | None = None) -> None:
    """Wait for work in progress (shutdown, tests); past `timeout` it is
    cancelled."""
    if not _pending:
        return
    pending = list(_pending)
    _, late = await asyncio.wait(pending, timeout=timeout)
    for task in late:
        task.cancel()
    if late:
        await asyncio.gather(*late, return_exceptions=True)
