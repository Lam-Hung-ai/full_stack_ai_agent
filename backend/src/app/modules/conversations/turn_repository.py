"""Turns of a conversation: the tree, its branches and their status."""

from typing import Any
from uuid import UUID

from sqlalchemy import (
    RowMapping,
    and_,
    func,
    insert,
    literal,
    or_,
    select,
    update,
)
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.database.generated_tables import (
    t_conversations as conversations,
)
from app.infrastructure.database.generated_tables import t_turns as turns
from app.infrastructure.database.generated_tables import t_users as users
from app.modules.conversations.schemas import ACTIVE_STATUSES


class TurnRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get(self, *, conversation_id: UUID, turn_id: UUID) -> RowMapping | None:
        statement = select(turns).where(
            turns.c.conversation_id == conversation_id,
            turns.c.id == turn_id,
        )
        return (await self._session.execute(statement)).mappings().one_or_none()

    async def exists(self, *, turn_id: UUID) -> bool:
        statement = select(turns.c.id).where(turns.c.id == turn_id)
        return (await self._session.execute(statement)).first() is not None

    async def has_any(self, *, conversation_id: UUID) -> bool:
        statement = (
            select(turns.c.id)
            .where(turns.c.conversation_id == conversation_id)
            .limit(1)
        )
        return (await self._session.execute(statement)).first() is not None

    async def get_active(self, *, conversation_id: UUID) -> RowMapping | None:
        """The whole active assistant row, if any (one per conversation)."""
        statement = select(turns).where(
            turns.c.conversation_id == conversation_id,
            turns.c.role == "assistant",
            turns.c.status.in_(ACTIVE_STATUSES),
        )
        return (await self._session.execute(statement)).mappings().one_or_none()

    async def tree(self, *, conversation_id: UUID) -> list[RowMapping]:
        """Every turn of the conversation, oldest first (sibling order)."""
        statement = (
            select(turns)
            .where(turns.c.conversation_id == conversation_id)
            .order_by(turns.c.created_at, turns.c.id)
        )
        return list((await self._session.execute(statement)).mappings())

    async def active_of_owner(
        self, *, workspace_id: UUID, owner_user_id: UUID
    ) -> list[RowMapping]:
        """Unfinished assistant rows in every chat the user owns in a workspace."""
        statement = (
            select(turns)
            .join(conversations, conversations.c.id == turns.c.conversation_id)
            .where(
                conversations.c.workspace_id == workspace_id,
                conversations.c.owner_user_id == owner_user_id,
                turns.c.role == "assistant",
                turns.c.status.in_(ACTIVE_STATUSES),
            )
        )
        return list((await self._session.execute(statement)).mappings())

    async def active_of_author(
        self, *, workspace_id: UUID, user_id: UUID
    ) -> list[RowMapping]:
        """Unfinished assistant rows the user sent in any chat of a workspace
        (their own chats' rows without an author count too)."""
        statement = (
            select(turns)
            .join(conversations, conversations.c.id == turns.c.conversation_id)
            .where(
                conversations.c.workspace_id == workspace_id,
                turns.c.role == "assistant",
                turns.c.status.in_(ACTIVE_STATUSES),
                or_(
                    turns.c.author_user_id == user_id,
                    and_(
                        turns.c.author_user_id.is_(None),
                        conversations.c.owner_user_id == user_id,
                    ),
                ),
            )
        )
        return list((await self._session.execute(statement)).mappings())

    async def names(self, *, user_ids: set[UUID]) -> dict[UUID, str]:
        """Display names (`users.name`) of the given users."""
        if not user_ids:
            return {}
        rows = await self._session.execute(
            select(users.c.id, users.c.name).where(users.c.id.in_(user_ids))
        )
        return {row.id: row.name for row in rows}

    async def active_assistant(self, *, conversation_id: UUID) -> RowMapping | None:
        statement = select(turns.c.id, turns.c.status).where(
            turns.c.conversation_id == conversation_id,
            turns.c.role == "assistant",
            turns.c.status.in_(ACTIVE_STATUSES),
        )
        return (await self._session.execute(statement)).mappings().one_or_none()

    async def insert(
        self,
        *,
        turn_id: UUID | None = None,
        conversation_id: UUID,
        parent_turn_id: UUID | None,
        role: str,
        status: str,
        content: list[dict[str, Any]],
        author_user_id: UUID | None = None,
    ) -> RowMapping:
        values: dict[str, Any] = {
            "conversation_id": conversation_id,
            "parent_turn_id": parent_turn_id,
            "role": role,
            "status": status,
            "content": content,
            "author_user_id": author_user_id,
        }
        if turn_id is not None:
            values["id"] = turn_id
        statement = insert(turns).values(values).returning(turns)
        return (await self._session.execute(statement)).mappings().one()

    async def set_status(
        self,
        *,
        turn_id: UUID,
        status: str,
        content: list[dict[str, Any]] | None = None,
        metadata: dict[str, Any] | None = None,
        expected: frozenset[str] = ACTIVE_STATUSES,
    ) -> bool:
        """Change a turn still in one of `expected` (by default any active
        status): terminal rows are immutable, and a turn finishing after a stop
        already marked it cancelled is a no-op. True when the row changed."""
        values: dict[str, Any] = {"status": status}
        if content is not None:
            values["content"] = content
        if metadata is not None:
            values["metadata"] = metadata
        result = await self._session.execute(
            update(turns)
            .where(turns.c.id == turn_id, turns.c.status.in_(expected))
            .values(values)
            .returning(turns.c.id)
        )
        return result.first() is not None

    async def running_seconds(self, *, turn_id: UUID) -> float | None:
        """Seconds since the row last changed. Nothing writes a turn while it
        runs, so when a run saves its outcome this is how long that run took
        (from going `running`, after any wait for a slot)."""
        statement = select(
            func.extract("epoch", func.now() - turns.c.updated_at)
        ).where(turns.c.id == turn_id)
        value = (await self._session.execute(statement)).scalar_one_or_none()
        return None if value is None else float(value)

    async def links(self, *, conversation_id: UUID) -> list[tuple[UUID, UUID | None]]:
        """(id, parent) of every turn, oldest first (turns_history_idx)."""
        statement = (
            select(turns.c.id, turns.c.parent_turn_id)
            .where(turns.c.conversation_id == conversation_id)
            .order_by(turns.c.created_at, turns.c.id)
        )
        rows = (await self._session.execute(statement)).all()
        return [(row.id, row.parent_turn_id) for row in rows]

    async def branch(self, *, conversation_id: UUID, leaf_id: UUID) -> list[RowMapping]:
        """The path from `leaf_id` up to the root, returned root first.

        Follows parent links, never creation time: siblings from edits and
        regenerations share a parent and must not leak into the path."""
        path = (
            select(turns, literal(0).label("depth"))
            .where(
                turns.c.conversation_id == conversation_id,
                turns.c.id == leaf_id,
            )
            .cte("path", recursive=True)
        )
        parent = turns.alias("parent")
        path = path.union_all(
            select(parent, (path.c.depth + 1).label("depth")).where(
                parent.c.id == path.c.parent_turn_id,
                parent.c.conversation_id == conversation_id,
            )
        )
        statement = select(path).order_by(path.c.depth.desc())
        return list((await self._session.execute(statement)).mappings().all())
