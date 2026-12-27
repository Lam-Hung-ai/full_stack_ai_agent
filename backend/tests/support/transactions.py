"""What the app's connections are doing, seen from the test's own connection."""

import asyncio


def open_transactions(db) -> int:
    """Sessions that began a transaction and are not running a statement: the
    app is doing something else while it keeps a pooled connection."""
    (row,) = db(
        "SELECT count(*) AS n FROM pg_stat_activity "
        "WHERE datname = current_database() AND state = 'idle in transaction'"
    )
    return row["n"]


async def someone_waits_for_a_lock(db) -> None:
    for _ in range(500):
        (row,) = db(
            "SELECT count(*) AS n FROM pg_stat_activity "
            "WHERE datname = current_database() AND wait_event_type = 'Lock'"
        )
        if row["n"]:
            return
        await asyncio.sleep(0.01)
    raise AssertionError("nobody waits for a lock")
