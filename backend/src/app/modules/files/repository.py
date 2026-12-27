from collections.abc import Collection
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import RowMapping, delete, exists, insert, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.database.generated_tables import (
    t_conversation_copy_files as copy_files,
)
from app.infrastructure.database.generated_tables import (
    t_share_snapshot_files as snapshot_files,
)
from app.infrastructure.database.generated_tables import t_stored_files as stored_files
from app.infrastructure.database.generated_tables import t_turn_files as turn_files
from app.modules.files.schemas import StoredFile


def _file(row: RowMapping) -> StoredFile:
    return StoredFile(
        id=row["id"],
        bucket=row["bucket"],
        object_key=row["object_key"],
        original_name=row["original_name"],
        content_type=row["content_type"],
        size_bytes=row["size_bytes"],
        checksum_sha256=row["checksum_sha256"],
        uploaded_by=row["uploaded_by"],
    )


class FileRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, **values: Any) -> StoredFile:
        statement = insert(stored_files).values(**values).returning(stored_files)
        return _file((await self._session.execute(statement)).mappings().one())

    async def by_ids(self, ids: Collection[UUID]) -> list[StoredFile]:
        """Live private files among `ids`; callers check whose they are."""
        statement = select(stored_files).where(
            stored_files.c.id.in_(ids),
            stored_files.c.deleted_at.is_(None),
            stored_files.c.visibility == "private",
        )
        return [
            _file(row) for row in (await self._session.execute(statement)).mappings()
        ]

    async def unattached(
        self, *, created_before: datetime, limit: int
    ) -> list[RowMapping]:
        """Files nothing refers to: no turn, snapshot or copy (RR-17)."""
        statement = (
            select(stored_files)
            .where(
                stored_files.c.deleted_at.is_(None),
                stored_files.c.created_at < created_before,
                ~exists().where(turn_files.c.stored_file_id == stored_files.c.id),
                ~exists().where(snapshot_files.c.stored_file_id == stored_files.c.id),
                ~exists().where(
                    or_(
                        copy_files.c.source_stored_file_id == stored_files.c.id,
                        copy_files.c.target_stored_file_id == stored_files.c.id,
                    )
                ),
            )
            .order_by(stored_files.c.created_at)
            .limit(limit)
        )
        return list((await self._session.execute(statement)).mappings())

    async def remove(self, *, file_id: UUID) -> None:
        """The trigger refuses while anything still refers to the file."""
        await self._session.execute(
            delete(stored_files).where(stored_files.c.id == file_id)
        )
