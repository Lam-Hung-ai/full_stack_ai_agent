"""Which files a turn carries (`turn_files`)."""

from collections.abc import Collection
from uuid import UUID

from sqlalchemy import RowMapping, func, insert, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.database.generated_tables import t_stored_files as stored_files
from app.infrastructure.database.generated_tables import t_turn_files as turn_files
from app.infrastructure.database.generated_tables import t_turns as turns


class AttachmentRepository:
    """Owns `turn_files`. Joins `stored_files` (files) read-only."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def count(self, *, turn_id: UUID) -> int:
        statement = (
            select(func.count())
            .select_from(turn_files)
            .where(turn_files.c.turn_id == turn_id)
        )
        return (await self._session.execute(statement)).scalar_one()

    async def in_conversation(
        self, *, conversation_id: UUID, file_id: UUID
    ) -> RowMapping | None:
        """The file, if a turn of the conversation is linked to it
        (as `can_read_conversation_file` requires)."""
        statement = (
            select(stored_files)
            .join(turn_files, turn_files.c.stored_file_id == stored_files.c.id)
            .join(turns, turns.c.id == turn_files.c.turn_id)
            .where(
                turns.c.conversation_id == conversation_id,
                stored_files.c.id == file_id,
                stored_files.c.deleted_at.is_(None),
            )
            .limit(1)
        )
        return (await self._session.execute(statement)).mappings().one_or_none()

    async def links_of(self, *, conversation_id: UUID) -> list[RowMapping]:
        """(turn_id, file row) of every file attached in the conversation."""
        statement = (
            select(turn_files.c.turn_id, stored_files)
            .join(stored_files, stored_files.c.id == turn_files.c.stored_file_id)
            .join(turns, turns.c.id == turn_files.c.turn_id)
            .where(turns.c.conversation_id == conversation_id)
        )
        return list((await self._session.execute(statement)).mappings())

    async def link(self, *, turn_id: UUID, file_ids: Collection[UUID]) -> None:
        """Attach files to a turn that is not terminal yet (trigger)."""
        if file_ids:
            await self._session.execute(
                insert(turn_files).values(
                    [{"turn_id": turn_id, "stored_file_id": f} for f in file_ids]
                )
            )
