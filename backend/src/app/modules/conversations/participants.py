"""Members invited into an organization chat: who they are, who may be added,
and the chats shared with a user (FEAT-1)."""

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.common.errors import fail
from app.common.pagination import PageParams, Pagination
from app.common.principal import Principal
from app.modules.conversations.participant_repository import ParticipantRepository
from app.modules.conversations.schemas import (
    MAX_PARTICIPANTS,
    Author,
    ParticipantCandidatesResponse,
    ParticipantsResponse,
    ParticipantsUpdate,
    SharedConversationItem,
    SharedConversationListResponse,
)
from app.modules.conversations.service import ConversationService


class ParticipantService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._chats = ConversationService(session)
        self._participants = ParticipantRepository(session)

    async def shared_with_me(
        self, *, user: Principal, params: PageParams
    ) -> SharedConversationListResponse:
        """Chats other members invited the user into, newest activity first."""
        rows, total = await self._participants.shared_with(
            user_id=user.id, limit=params.page_size, offset=params.offset
        )
        return SharedConversationListResponse(
            data=[
                SharedConversationItem(
                    id=row["id"],
                    title=row["title"],
                    workspace_id=row["workspace_id"],
                    owner=Author(
                        user_id=row["owner_user_id"], display_name=row["owner_name"]
                    ),
                    created_at=row["created_at"],
                    updated_at=row["updated_at"],
                )
                for row in rows
            ],
            pagination=Pagination.of(params, total),
        )

    async def participants(
        self, *, user: Principal, conversation_id: UUID
    ) -> ParticipantsResponse:
        """The owner and the invited members; the owner and any participant may
        read it (a personal workspace's chat has only its owner)."""
        row = await self._chats.require_readable(
            user=user, conversation_id=conversation_id
        )
        return await self._listed(row["id"])

    async def replace_participants(
        self, *, user: Principal, conversation_id: UUID, data: ParticipantsUpdate
    ) -> tuple[ParticipantsResponse, Sequence[UUID]]:
        """The owner sets who is invited. Holds the chat's row lock, the
        one every turn start takes, so a removed member either started before
        this (the caller then stops their turn) or is refused after it. Returns
        the list and who was removed."""
        row, workspace = await self._chats.owned(
            user=user, conversation_id=conversation_id, lock=True
        )
        wanted = list(dict.fromkeys(data.user_ids))
        organization_id = workspace.organization_id
        if organization_id is None:
            if wanted:
                fail(422, "personal_workspace")
            return await self._listed(row["id"]), []
        if len(wanted) > MAX_PARTICIPANTS or (
            row["owner_user_id"] in wanted
            or set(wanted)
            != await self._participants.invitable(
                organization_id=organization_id, user_ids=wanted
            )
        ):
            fail(422, "invalid_participants")
        removed = await self._participants.set_participants(
            conversation_id=conversation_id,
            organization_id=organization_id,
            user_ids=wanted,
        )
        await self._session.commit()
        return await self._listed(conversation_id), removed

    async def participant_candidates(
        self, *, user: Principal, conversation_id: UUID
    ) -> ParticipantCandidatesResponse:
        """Owner only: who may be invited. A member without `member.manage` cannot
        list the organization's members, so the dialog reads this instead; it
        shows only active members' names and emails, to the chat's owner."""
        row, workspace = await self._chats.owned(
            user=user, conversation_id=conversation_id
        )
        if workspace.organization_id is None:
            return ParticipantCandidatesResponse(data=[])
        rows = await self._participants.candidates(
            organization_id=workspace.organization_id,
            exclude_user_id=row["owner_user_id"],
        )
        return ParticipantCandidatesResponse.model_validate(
            {"data": [dict(x) for x in rows]}
        )

    async def _listed(self, conversation_id: UUID) -> ParticipantsResponse:
        rows = await self._participants.participants(conversation_id=conversation_id)
        return ParticipantsResponse.model_validate(
            {"data": [dict(row) for row in rows]}
        )
