from typing import Any
from uuid import UUID

from sqlalchemy import (
    ColumnElement,
    Join,
    RowMapping,
    and_,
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
    t_conversation_user_state as user_state,
)
from app.infrastructure.database.generated_tables import (
    t_conversations as conversations,
)
from app.infrastructure.database.generated_tables import (
    t_organization_members as members,
)
from app.infrastructure.database.generated_tables import t_turns as turns
from app.infrastructure.database.generated_tables import t_workspaces as workspaces
from app.modules.conversations.schemas import ConversationSort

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
            not_unfinished_copy(),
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
            not_unfinished_copy(),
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
                not_unfinished_copy(),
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
            not_unfinished_copy(),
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


def not_unfinished_copy() -> ColumnElement[bool]:
    """A copy stays hidden until its job completes, as
    `can_read_conversation` says (database phase 1 §13)."""
    return ~exists().where(
        copy_jobs.c.target_conversation_id == conversations.c.id,
        copy_jobs.c.status != "completed",
    )
