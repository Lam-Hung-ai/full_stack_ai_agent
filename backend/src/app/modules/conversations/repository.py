from typing import Any
from uuid import UUID

from sqlalchemy import (
    ColumnElement,
    Join,
    RowMapping,
    and_,
    delete,
    exists,
    func,
    insert,
    literal,
    or_,
    select,
    update,
)
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.clock import now
from app.infrastructure.database.generated_tables import (
    t_conversation_copy_jobs as copy_jobs,
)
from app.infrastructure.database.generated_tables import (
    t_conversation_participants as participants,
)
from app.infrastructure.database.generated_tables import (
    t_conversation_user_state as user_state,
)
from app.infrastructure.database.generated_tables import (
    t_conversations as conversations,
)
from app.infrastructure.database.generated_tables import (
    t_organization_members as members,
)
from app.infrastructure.database.generated_tables import t_turns as turns
from app.infrastructure.database.generated_tables import t_users as users
from app.infrastructure.database.generated_tables import t_workspaces as workspaces
from app.modules.conversations.schemas import ACTIVE_STATUSES, ConversationSort

DEFAULT_TITLE = "Cuộc trò chuyện mới"

#: Pin/archive/folder live per user in `conversation_user_state`; the same
#: named columns on `conversations` are legacy and never read.
_STATE_COLUMNS = ("pinned_at", "archived_at", "folder_id")


def _with_state(user_id: UUID) -> Join:
    """`conversations` joined to the user's own state row (none = all null).
    The state row must carry the organization of the chat's workspace (NULL for
    a personal workspace), so a row of another tenant is never read."""
    return conversations.join(
        workspaces, workspaces.c.id == conversations.c.workspace_id
    ).outerjoin(
        user_state,
        (user_state.c.conversation_id == conversations.c.id)
        & (user_state.c.user_id == user_id)
        & user_state.c.organization_id.is_not_distinct_from(
            workspaces.c.organization_id
        ),
    )


def _in_workspace_of(user_id: UUID) -> ColumnElement[bool]:
    """The chat's workspace (already joined by `_with_state`) is one the user
    belongs to: their personal one, or an organization with their active
    membership."""
    return or_(
        workspaces.c.personal_user_id == user_id,
        exists().where(
            members.c.organization_id == workspaces.c.organization_id,
            members.c.user_id == user_id,
            members.c.is_active,
        ),
    )


def _readable_by(user_id: UUID) -> ColumnElement[bool]:
    """The user may read the chat live: the owner (still in the workspace), or a
    listed participant while the participant, the owner and the organization are
    all active (`can_read_conversation`). Needs `_with_state`'s joins."""
    return or_(
        and_(conversations.c.owner_user_id == user_id, _in_workspace_of(user_id)),
        and_(
            conversations.c.owner_user_id != user_id,
            func.chat_app.can_read_conversation(user_id, conversations.c.id),
        ),
    )


def _conversation_columns(user_id: UUID) -> list[ColumnElement[Any]]:
    """Every conversation column, with the user's state in place of the legacy
    pin/archive/folder columns, and whether the user owns the chat."""
    return [
        *(c for c in conversations.c if c.name not in _STATE_COLUMNS),
        *(user_state.c[name].label(name) for name in _STATE_COLUMNS),
        (conversations.c.owner_user_id == user_id).label("is_owner"),
    ]


class ConversationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(
        self, *, workspace_id: UUID, owner_user_id: UUID, title: str | None
    ) -> RowMapping:
        values: dict[str, Any] = {
            "workspace_id": workspace_id,
            "owner_user_id": owner_user_id,
        }
        if title:
            values["title"] = title
        statement = insert(conversations).values(values).returning(conversations)
        return (await self._session.execute(statement)).mappings().one()

    async def list_for_owner(
        self,
        *,
        workspace_id: UUID,
        owner_user_id: UUID,
        archived: bool,
        folder_id: UUID | None,
        unfiled: bool,
        pinned: bool | None = None,
        sort: ConversationSort = "updated",
        limit: int,
        offset: int,
    ) -> tuple[list[RowMapping], int]:
        scope = [
            conversations.c.workspace_id == workspace_id,
            conversations.c.owner_user_id == owner_user_id,
            conversations.c.deleted_at.is_(None),
            _not_unfinished_copy(),
            user_state.c.archived_at.is_not(None)
            if archived
            else user_state.c.archived_at.is_(None),
        ]
        if folder_id is not None:
            scope.append(user_state.c.folder_id == folder_id)
        elif unfiled:
            scope.append(user_state.c.folder_id.is_(None))
        if pinned is not None:
            scope.append(
                user_state.c.pinned_at.is_not(None)
                if pinned
                else user_state.c.pinned_at.is_(None)
            )
        source = _with_state(owner_user_id)
        newest = (
            conversations.c.created_at
            if sort == "created"
            else conversations.c.updated_at
        )
        total = (
            await self._session.execute(
                select(func.count()).select_from(source).where(*scope)
            )
        ).scalar_one()
        statement = (
            select(
                conversations.c.id,
                conversations.c.title,
                user_state.c.pinned_at,
                user_state.c.archived_at,
                user_state.c.folder_id,
                conversations.c.created_at,
                conversations.c.updated_at,
            )
            .select_from(source)
            .where(*scope)
            # Pinned chats first, then newest (by activity, the
            # conversations_sidebar_idx order); id breaks ties for a stable
            # page boundary.
            .order_by(
                user_state.c.pinned_at.desc().nulls_last(),
                newest.desc(),
                conversations.c.id.desc(),
            )
            .limit(limit)
            .offset(offset)
        )
        rows = (await self._session.execute(statement)).mappings().all()
        return list(rows), total

    async def search_for_owner(
        self,
        *,
        workspace_id: UUID,
        owner_user_id: UUID,
        pattern: str,
        limit: int,
        offset: int,
    ) -> tuple[list[RowMapping], int]:
        """Chats whose title or some turn text matches the LIKE `pattern`
        (compared as `search_key` forms), with the newest matching turn."""
        key = func.chat_app.search_key
        wanted = key(literal(pattern))
        text_of = func.chat_app.turn_text(turns.c.content)
        match = (
            select(turns.c.id.label("turn_id"), text_of.label("turn_text"))
            .where(
                turns.c.conversation_id == conversations.c.id,
                key(text_of).like(wanted),
            )
            .order_by(turns.c.created_at.desc())
            .limit(1)
            .lateral("match")
        )
        scope = [
            conversations.c.workspace_id == workspace_id,
            conversations.c.owner_user_id == owner_user_id,
            conversations.c.deleted_at.is_(None),
            _not_unfinished_copy(),
            key(conversations.c.title).like(wanted) | match.c.turn_id.is_not(None),
        ]
        source = _with_state(owner_user_id).outerjoin(match, literal(True))
        total = (
            await self._session.execute(
                select(func.count()).select_from(source).where(*scope)
            )
        ).scalar_one()
        statement = (
            select(
                conversations.c.id,
                conversations.c.title,
                user_state.c.archived_at,
                conversations.c.updated_at,
                match.c.turn_id,
                match.c.turn_text,
            )
            .select_from(source)
            .where(*scope)
            .order_by(conversations.c.updated_at.desc(), conversations.c.id.desc())
            .limit(limit)
            .offset(offset)
        )
        rows = (await self._session.execute(statement)).mappings().all()
        return list(rows), total

    async def all_for_owner(
        self, *, workspace_id: UUID, owner_user_id: UUID
    ) -> list[RowMapping]:
        """Every live chat of the owner in the workspace, archived ones too,
        oldest first (export)."""
        statement = (
            select(*_conversation_columns(owner_user_id))
            .select_from(_with_state(owner_user_id))
            .where(
                conversations.c.workspace_id == workspace_id,
                conversations.c.owner_user_id == owner_user_id,
                conversations.c.deleted_at.is_(None),
                _not_unfinished_copy(),
            )
            .order_by(conversations.c.created_at, conversations.c.id)
        )
        return list((await self._session.execute(statement)).mappings())

    async def get_for_user(
        self, *, conversation_id: UUID, user_id: UUID, lock: bool = False
    ) -> RowMapping | None:
        """The chat as `user_id` may read it (owner or participant), with that
        user's own pin/archive/folder and `is_owner`; None when they may not."""
        scope = [
            conversations.c.id == conversation_id,
            conversations.c.deleted_at.is_(None),
            _not_unfinished_copy(),
            _readable_by(user_id),
        ]
        source = _with_state(user_id)
        if lock:
            # Lock first, read in a new statement: a statement that waited for
            # the lock would otherwise decide on data from before the writer
            # that held it committed (a participant removed, a state change).
            locked = await self._session.execute(
                select(conversations.c.id)
                .select_from(source)
                .where(*scope)
                .with_for_update(of=conversations)
            )
            if locked.first() is None:
                return None
        statement = (
            select(*_conversation_columns(user_id)).select_from(source).where(*scope)
        )
        return (await self._session.execute(statement)).mappings().one_or_none()

    async def update(
        self,
        *,
        conversation_id: UUID,
        owner_user_id: UUID | None = None,
        **values: Any,
    ) -> RowMapping:
        """Change the chat. With `owner_user_id` only that owner's chat changes
        (a second guard behind the service's check); without it the caller has
        already authorized the write, as a participant starting a turn."""
        scope = [conversations.c.id == conversation_id]
        if owner_user_id is not None:
            scope.append(conversations.c.owner_user_id == owner_user_id)
        statement = (
            update(conversations)
            .where(*scope)
            .values(**values)
            .returning(conversations)
        )
        return (await self._session.execute(statement)).mappings().one()

    async def participants(self, *, conversation_id: UUID) -> list[RowMapping]:
        """The owner first, then the invited members by when they were added."""
        owner = (
            select(
                conversations.c.owner_user_id.label("user_id"),
                users.c.name.label("display_name"),
                literal(True).label("is_owner"),
                literal(0).label("rank"),
                conversations.c.created_at.label("added_at"),
            )
            .join(users, users.c.id == conversations.c.owner_user_id)
            .where(conversations.c.id == conversation_id)
        )
        invited = (
            select(
                participants.c.user_id,
                users.c.name.label("display_name"),
                literal(False).label("is_owner"),
                literal(1).label("rank"),
                participants.c.created_at.label("added_at"),
            )
            .join(users, users.c.id == participants.c.user_id)
            .where(participants.c.conversation_id == conversation_id)
        )
        union = owner.union_all(invited).subquery()
        statement = select(
            union.c.user_id, union.c.display_name, union.c.is_owner
        ).order_by(union.c.rank, union.c.added_at, union.c.user_id)
        return list((await self._session.execute(statement)).mappings())

    async def invitable(
        self, *, organization_id: UUID, user_ids: list[UUID]
    ) -> set[UUID]:
        """Which of `user_ids` are active members (of active accounts) of the
        organization. A read-only join of the generated tables (AGENTS §6.4);
        the members module is not imported (it imports this one)."""
        statement = (
            select(members.c.user_id)
            .join(users, users.c.id == members.c.user_id)
            .where(
                members.c.organization_id == organization_id,
                members.c.user_id.in_(user_ids),
                members.c.is_active,
                users.c.is_active,
            )
        )
        return set((await self._session.execute(statement)).scalars())

    async def candidates(
        self, *, organization_id: UUID, exclude_user_id: UUID
    ) -> list[RowMapping]:
        """Active members (of active accounts) of the organization, by name: who
        the owner may invite. Read-only join of the generated tables (AGENTS §6.4)."""
        statement = (
            select(
                members.c.user_id,
                users.c.name.label("display_name"),
                users.c.email,
            )
            .join(users, users.c.id == members.c.user_id)
            .where(
                members.c.organization_id == organization_id,
                members.c.user_id != exclude_user_id,
                members.c.is_active,
                users.c.is_active,
            )
            .order_by(users.c.name, members.c.user_id)
        )
        return list((await self._session.execute(statement)).mappings())

    async def set_participants(
        self,
        *,
        conversation_id: UUID,
        organization_id: UUID,
        user_ids: list[UUID],
    ) -> list[UUID]:
        """Make `user_ids` the participants; returns who was removed. A removed
        person's pin/archive/folder state goes with them."""
        wanted = set(user_ids)
        scope = participants.c.conversation_id == conversation_id
        removed = list(
            (
                await self._session.execute(
                    delete(participants)
                    .where(scope, participants.c.user_id.not_in(wanted))
                    .returning(participants.c.user_id)
                )
            ).scalars()
        )
        if removed:
            await self._session.execute(
                delete(user_state).where(
                    user_state.c.conversation_id == conversation_id,
                    user_state.c.user_id.in_(removed),
                )
            )
        if wanted:
            await self._session.execute(
                pg_insert(participants)
                .values(
                    [
                        {
                            "conversation_id": conversation_id,
                            "user_id": user_id,
                            "organization_id": organization_id,
                        }
                        for user_id in sorted(wanted)
                    ]
                )
                .on_conflict_do_nothing(
                    index_elements=[
                        participants.c.conversation_id,
                        participants.c.user_id,
                    ]
                )
            )
        return removed

    async def shared_with(
        self, *, user_id: UUID, limit: int, offset: int
    ) -> tuple[list[RowMapping], int]:
        """Chats the user takes part in (never their own), newest first."""
        scope = [
            participants.c.user_id == user_id,
            conversations.c.owner_user_id != user_id,
            conversations.c.deleted_at.is_(None),
            _not_unfinished_copy(),
            func.chat_app.can_read_conversation(user_id, conversations.c.id),
        ]
        source = participants.join(
            conversations, conversations.c.id == participants.c.conversation_id
        ).join(users, users.c.id == conversations.c.owner_user_id)
        total = (
            await self._session.execute(
                select(func.count()).select_from(source).where(*scope)
            )
        ).scalar_one()
        statement = (
            select(
                conversations.c.id,
                conversations.c.title,
                conversations.c.workspace_id,
                conversations.c.owner_user_id,
                users.c.name.label("owner_name"),
                conversations.c.created_at,
                conversations.c.updated_at,
            )
            .select_from(source)
            .where(*scope)
            .order_by(conversations.c.updated_at.desc(), conversations.c.id.desc())
            .limit(limit)
            .offset(offset)
        )
        return list((await self._session.execute(statement)).mappings()), total

    async def set_user_state(
        self,
        *,
        conversation_id: UUID,
        user_id: UUID,
        organization_id: UUID | None,
        **values: Any,
    ) -> None:
        """Upsert the given pin/archive/folder values of one user's state row;
        the columns not given keep their value."""
        insert_statement = pg_insert(user_state).values(
            conversation_id=conversation_id,
            user_id=user_id,
            organization_id=organization_id,
            **values,
        )
        await self._session.execute(
            insert_statement.on_conflict_do_update(
                index_elements=[user_state.c.conversation_id, user_state.c.user_id],
                set_=values,
            )
        )

    async def rename_if(
        self, *, conversation_id: UUID, expected: str, title: str
    ) -> bool:
        """Rename only while the title is still `expected`: a rename by the
        user meanwhile wins (C07)."""
        result = await self._session.execute(
            update(conversations)
            .where(
                conversations.c.id == conversation_id,
                conversations.c.title == expected,
                conversations.c.deleted_at.is_(None),
            )
            .values(title=title)
            .returning(conversations.c.id)
        )
        return result.first() is not None

    async def soft_delete(self, *, conversation_id: UUID, owner_user_id: UUID) -> None:
        await self._session.execute(
            update(conversations)
            .where(
                conversations.c.id == conversation_id,
                conversations.c.owner_user_id == owner_user_id,
            )
            .values(deleted_at=now())
        )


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


def _not_unfinished_copy() -> ColumnElement[bool]:
    """A copy stays hidden until its job completes, as
    `can_read_conversation` says (database phase 1 §13)."""
    return ~exists().where(
        copy_jobs.c.target_conversation_id == conversations.c.id,
        copy_jobs.c.status != "completed",
    )
