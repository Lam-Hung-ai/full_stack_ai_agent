"""Members invited into a chat (`conversation_participants`) and their view of it."""

from uuid import UUID

from sqlalchemy import (
    RowMapping,
    delete,
    func,
    literal,
    select,
)
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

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
from app.infrastructure.database.generated_tables import t_users as users
from app.modules.conversations.repository import not_unfinished_copy


class ParticipantRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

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
        `organizations` is not imported (it imports this module)."""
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
            not_unfinished_copy(),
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
