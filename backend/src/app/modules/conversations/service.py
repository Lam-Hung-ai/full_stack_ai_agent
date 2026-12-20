"""Conversations of a member: create, list, read, rename, organize, export
and delete (use cases C01, C08, C09). Turns are in `turns.py`."""

import logging
from collections.abc import AsyncIterator, Sequence
from typing import Any
from uuid import UUID

from sqlalchemy import RowMapping
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.dependencies.auth import Principal
from app.common.exceptions.handlers import fail
from app.common.schemas.pagination import PageParams, Pagination
from app.config.security import now
from app.database.session import SessionFactory
from app.modules.authorization.service import AuthorizationService
from app.modules.conversations import search
from app.modules.conversations.export import archive_name, export_zip
from app.modules.conversations.repository import (
    ConversationRepository,
    TurnRepository,
)
from app.modules.conversations.schemas import (
    MAX_PARTICIPANTS,
    ActiveAssistant,
    Author,
    ConversationCreate,
    ConversationListItem,
    ConversationListResponse,
    ConversationResponse,
    ConversationSearchItem,
    ConversationSearchResponse,
    ConversationSort,
    ConversationUpdate,
    CurrentTurnUpdate,
    HistoryResponse,
    ParticipantCandidatesResponse,
    ParticipantsResponse,
    ParticipantsUpdate,
    SharedConversationItem,
    SharedConversationListResponse,
    TurnResponse,
)
from app.modules.conversations.tree import TurnTree
from app.modules.folders.service import FolderService
from app.modules.workspaces.schemas import WorkspaceContext
from app.modules.workspaces.service import WorkspaceService

logger = logging.getLogger(__name__)


class ConversationService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._conversations = ConversationRepository(session)
        self._turns = TurnRepository(session)

    async def create(
        self, *, user: Principal, workspace: WorkspaceContext, data: ConversationCreate
    ) -> ConversationResponse:
        await AuthorizationService(self._session).require(
            workspace, "conversation", "create"
        )
        row = await self._conversations.create(
            workspace_id=workspace.id, owner_user_id=user.id, title=data.title
        )
        await self._session.commit()
        return ConversationResponse.model_validate({**dict(row), "is_owner": True})

    async def list(
        self,
        *,
        user: Principal,
        workspace: WorkspaceContext,
        params: PageParams,
        archived: bool = False,
        folder_id: UUID | None = None,
        unfiled: bool = False,
        pinned: bool | None = None,
        sort: ConversationSort = "updated",
    ) -> ConversationListResponse:
        rows, total = await self._conversations.list_for_owner(
            workspace_id=workspace.id,
            owner_user_id=user.id,
            archived=archived,
            folder_id=folder_id,
            unfiled=unfiled,
            pinned=pinned,
            sort=sort,
            limit=params.page_size,
            offset=params.offset,
        )
        return ConversationListResponse(
            data=[ConversationListItem.model_validate(dict(row)) for row in rows],
            pagination=Pagination.of(params, total),
        )

    async def search(
        self,
        *,
        user: Principal,
        workspace: WorkspaceContext,
        query: str,
        params: PageParams,
    ) -> ConversationSearchResponse:
        """The user's own chats in the workspace matching `query` by title or
        turn text, accents and case ignored; newest first (C09)."""
        query = " ".join(query.split())
        if len(query) < search.MIN_QUERY:
            fail(422, "query_too_short", details={"min": search.MIN_QUERY})
        rows, total = await self._conversations.search_for_owner(
            workspace_id=workspace.id,
            owner_user_id=user.id,
            pattern=search.like_pattern(query),
            limit=params.page_size,
            offset=params.offset,
        )
        return ConversationSearchResponse(
            data=[
                ConversationSearchItem(
                    id=row["id"],
                    title=row["title"],
                    archived_at=row["archived_at"],
                    updated_at=row["updated_at"],
                    turn_id=row["turn_id"],
                    snippet=search.snippet(row["turn_text"], query)
                    if row["turn_id"]
                    else None,
                )
                for row in rows
            ],
            pagination=Pagination.of(params, total),
        )

    async def export(
        self,
        *,
        user: Principal,
        workspace: WorkspaceContext,
        session_factory: SessionFactory,
    ) -> tuple[str, AsyncIterator[bytes]]:
        """The user's own chats of the workspace as a zip: its file name and
        its bytes, streamed. Nothing stays open on this request's session."""
        rows = await self._conversations.all_for_owner(
            workspace_id=workspace.id, owner_user_id=user.id
        )
        info = await WorkspaceService(self._session).get(
            user_id=user.id, workspace_id=workspace.id
        )
        await self._session.commit()
        label = "Cá nhân" if workspace.kind == "personal" else info.name or "Tổ chức"
        at = now()
        manifest = {
            "exported_at": at,
            "workspace_id": workspace.id,
            "workspace_kind": workspace.kind,
            "workspace_name": label,
            "user_email": user.email,
            "note": "Tệp đính kèm chỉ có tên, loại và cỡ; nội dung tệp không kèm theo.",
        }
        return archive_name(label, at), export_zip(
            session_factory=session_factory, conversations=rows, manifest=manifest
        )

    async def shared_with_me(
        self, *, user: Principal, params: PageParams
    ) -> SharedConversationListResponse:
        """Chats other members invited the user into, newest activity first."""
        rows, total = await self._conversations.shared_with(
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
        row = await self.require_readable(user=user, conversation_id=conversation_id)
        return await self._participants(row["id"])

    async def replace_participants(
        self, *, user: Principal, conversation_id: UUID, data: ParticipantsUpdate
    ) -> tuple[ParticipantsResponse, Sequence[UUID]]:
        """The owner sets who is invited (DEC-26). Holds the chat's row lock, the
        one every turn start takes, so a removed member either started before
        this (the caller then stops their turn) or is refused after it. Returns
        the list and who was removed."""
        row, workspace = await self.owned(
            user=user, conversation_id=conversation_id, lock=True
        )
        wanted = list(dict.fromkeys(data.user_ids))
        organization_id = workspace.organization_id
        if organization_id is None:
            if wanted:
                fail(422, "personal_workspace")
            return await self._participants(row["id"]), []
        if len(wanted) > MAX_PARTICIPANTS or (
            row["owner_user_id"] in wanted
            or set(wanted)
            != await self._conversations.invitable(
                organization_id=organization_id, user_ids=wanted
            )
        ):
            fail(422, "invalid_participants")
        removed = await self._conversations.set_participants(
            conversation_id=conversation_id,
            organization_id=organization_id,
            user_ids=wanted,
        )
        await self._session.commit()
        return await self._participants(conversation_id), removed

    async def participant_candidates(
        self, *, user: Principal, conversation_id: UUID
    ) -> ParticipantCandidatesResponse:
        """Owner only: who may be invited. A member without `member.manage` cannot
        list the organization's members, so the dialog reads this instead; it
        shows only active members' names and emails, to the chat's owner."""
        row, workspace = await self.owned(user=user, conversation_id=conversation_id)
        if workspace.organization_id is None:
            return ParticipantCandidatesResponse(data=[])
        rows = await self._conversations.candidates(
            organization_id=workspace.organization_id,
            exclude_user_id=row["owner_user_id"],
        )
        return ParticipantCandidatesResponse.model_validate(
            {"data": [dict(x) for x in rows]}
        )

    async def _participants(self, conversation_id: UUID) -> ParticipantsResponse:
        rows = await self._conversations.participants(conversation_id=conversation_id)
        return ParticipantsResponse.model_validate(
            {"data": [dict(row) for row in rows]}
        )

    async def get(
        self, *, user: Principal, conversation_id: UUID
    ) -> ConversationResponse:
        row = await self.require_readable(user=user, conversation_id=conversation_id)
        return await self._response(row)

    async def update(
        self, *, user: Principal, conversation_id: UUID, data: ConversationUpdate
    ) -> ConversationResponse:
        """The title is the chat's, for everyone; pin, archive and folder are
        the caller's own (DEC-13). The owner or a participant who may write."""
        row, workspace = await self.writer(
            user=user, conversation_id=conversation_id, lock=True
        )
        fields = data.model_fields_set
        state: dict[str, Any] = {}
        # Pinning again keeps the original time, so the order does not jump.
        if data.pinned is not None and data.pinned != (row["pinned_at"] is not None):
            state["pinned_at"] = now() if data.pinned else None
        if data.archived is not None and data.archived != (
            row["archived_at"] is not None
        ):
            state["archived_at"] = now() if data.archived else None
        if "folder_id" in fields:
            if data.folder_id is not None:
                # Only a folder of the caller's own (404 otherwise).
                await FolderService(self._session).require_owned(
                    user=user,
                    folder_id=data.folder_id,
                    workspace_id=row["workspace_id"],
                )
            state["folder_id"] = data.folder_id
        # The owner's pin/archive/folder change is chat activity, as before the
        # per-user state; a participant's must not reorder the owner's list.
        changes: dict[str, Any] = (
            {"updated_at": now()} if state and row["is_owner"] else {}
        )
        if data.title is not None:
            changes["title"] = data.title
        if changes:
            # `writer` authorized the caller (owner or participant) under the lock.
            await self._conversations.update(conversation_id=conversation_id, **changes)
        if state:
            await self._conversations.set_user_state(
                conversation_id=conversation_id,
                user_id=user.id,
                organization_id=workspace.organization_id,
                **state,
            )
        if changes or state:
            await self._session.commit()
            row = await self.require_readable(
                user=user, conversation_id=conversation_id
            )
        return await self._response(row)

    async def set_current_turn(
        self, *, user: Principal, conversation_id: UUID, data: CurrentTurnUpdate
    ) -> ConversationResponse:
        """Move the chat's saved branch to a turn of it, for everyone (DEC-14,
        DEC-21); no turn is created and the tree does not change."""
        await self.writer(user=user, conversation_id=conversation_id, lock=True)
        if (
            await self._turns.get(conversation_id=conversation_id, turn_id=data.turn_id)
            is None
        ):
            fail(422, "invalid_turn")
        await self._conversations.update(
            conversation_id=conversation_id, current_turn_id=data.turn_id
        )
        await self._session.commit()
        return await self.get(user=user, conversation_id=conversation_id)

    async def delete(self, *, user: Principal, conversation_id: UUID) -> None:
        await self.require_owned(user=user, conversation_id=conversation_id, lock=True)
        # The trigger revokes the source shares; copies stay (decisions §9).
        await self._conversations.soft_delete(
            conversation_id=conversation_id, owner_user_id=user.id
        )
        await self._session.commit()

    async def history(
        self,
        *,
        user: Principal,
        conversation_id: UUID,
        from_turn_id: UUID | None = None,
    ) -> HistoryResponse:
        """The saved current branch, or with `from_turn_id` the branch
        through that turn down its newest children. Reading never moves
        the saved pointer: which branch a tab shows is the client's (API §2)."""
        row = await self.require_readable(user=user, conversation_id=conversation_id)
        tree = TurnTree(await self._turns.links(conversation_id=conversation_id))
        if from_turn_id is None:
            leaf = row["current_turn_id"]
        elif from_turn_id in tree:
            leaf = tree.latest_leaf(from_turn_id)
        else:
            fail(404, "turn_not_found")
        path = (
            await self._turns.branch(conversation_id=conversation_id, leaf_id=leaf)
            if leaf
            else []
        )
        owner_id = row["owner_user_id"]
        names = await self._turns.names(
            user_ids={owner_id, *(t["author_user_id"] for t in path)} - {None}
        )
        return HistoryResponse(
            current_turn_id=leaf,
            data=[
                TurnResponse.model_validate(
                    {
                        **dict(turn),
                        "sibling_ids": tree.siblings(turn["id"]),
                        "work_seconds": turn["metadata"].get("work_seconds"),
                        # A turn saved before chats were shared is the owner's.
                        "author": Author(
                            user_id=(author := turn["author_user_id"] or owner_id),
                            display_name=names[author],
                        ),
                    }
                )
                for turn in path
            ],
        )

    async def require_owned(
        self, *, user: Principal, conversation_id: UUID, lock: bool = False
    ) -> RowMapping:
        row, _ = await self.owned(user=user, conversation_id=conversation_id, lock=lock)
        return row

    async def require_readable(
        self, *, user: Principal, conversation_id: UUID, lock: bool = False
    ) -> RowMapping:
        row, _ = await self.readable(
            user=user, conversation_id=conversation_id, lock=lock
        )
        return row

    async def owned(
        self, *, user: Principal, conversation_id: UUID, lock: bool = False
    ) -> tuple[RowMapping, WorkspaceContext]:
        """For what only the owner does (delete, snapshot share, manage the
        participants): a participant sees the chat, so they get 403; anyone
        else, 404."""
        row, workspace = await self.readable(
            user=user, conversation_id=conversation_id, lock=lock
        )
        if not row["is_owner"]:
            fail(403, "owner_required")
        return row, workspace

    async def writer(
        self, *, user: Principal, conversation_id: UUID, lock: bool = False
    ) -> tuple[RowMapping, WorkspaceContext]:
        """For every write a participant may do (send, edit, regenerate, answer,
        stop, rename, organize, move the branch): the owner, as before sharing,
        or a participant who also holds `conversation.create` in the workspace
        (DEC-20); read-only participants get 403 and can still read."""
        row, workspace = await self.readable(
            user=user, conversation_id=conversation_id, lock=lock
        )
        if not row["is_owner"]:
            await AuthorizationService(self._session).require(
                workspace, "conversation", "create"
            )
        return row, workspace

    async def readable(
        self, *, user: Principal, conversation_id: UUID, lock: bool = False
    ) -> tuple[RowMapping, WorkspaceContext]:
        """Chats are private to their owner and the members they invited
        (decisions §1); both must still belong to the chat's workspace.
        Anything else looks like 404. The workspace context is the caller's,
        so what they may do is theirs, never the owner's (INV-3)."""
        row = await self._conversations.get_for_user(
            conversation_id=conversation_id, user_id=user.id, lock=lock
        )
        if row is None:
            fail(404, "conversation_not_found")
        workspace = await WorkspaceService(self._session).context(
            user_id=user.id, workspace_id=row["workspace_id"]
        )
        return row, workspace

    async def _response(self, row: RowMapping) -> ConversationResponse:
        active = await self._turns.active_assistant(conversation_id=row["id"])
        return ConversationResponse.model_validate(
            {
                **dict(row),
                "active_assistant": ActiveAssistant.model_validate(dict(active))
                if active
                else None,
            }
        )
