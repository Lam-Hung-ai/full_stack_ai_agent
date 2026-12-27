"""Identity and access commands: `uv run iam sync-permissions`.

Run after `dbmate up` on every deployment. Organizations created before a
permission exists do not receive it automatically (database decisions: an
organization uses only what it has granted).
"""

import argparse
import asyncio


async def _sync_permissions() -> None:
    from app.infrastructure.database.session import dispose_engine, open_session
    from app.modules.authorization.service import AuthorizationService

    try:
        async with open_session() as session:
            await AuthorizationService(session).sync_catalog()
    finally:
        await dispose_engine()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["sync-permissions"])
    parser.parse_args()
    asyncio.run(_sync_permissions())
    print("✓ Permission catalog synchronized")


if __name__ == "__main__":
    main()
