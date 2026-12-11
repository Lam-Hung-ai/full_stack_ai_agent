"""Conversations of a member: create, list, read, rename, organize, export
and delete (use cases C01, C08, C09). Turns are in `turns.py`."""

import logging
from collections.abc import AsyncIterator, Sequence
from typing import Any
from uuid import UUID

from sqlalchemy import RowMapping
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.exceptions.handlers import fail
from app.common.principal import Principal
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
    ActiveAssistant,
    ConversationCreate,
    ConversationListItem,
    ConversationListResponse,
    ConversationResponse,
    ConversationSearchItem,
    ConversationSearchResponse,
    ConversationSort,
    ConversationUpdate,
    CopiedTurn,
    HistoryResponse,
    TurnResponse,
)
from app.modules.conversations.tree import TurnTree
from app.modules.files.service import FileService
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
        return ConversationResponse.model_validate(dict(row))

    async def turn_tree(self, conversation_id: UUID) -> Sequence[RowMapping]:
        """Every turn of the conversation, oldest first. No ownership check:
        the caller has authorised access to the conversation."""
        return await self._turns.tree(conversation_id=conversation_id)

    async def create_copy_target(
        self, workspace_id: UUID, owner_user_id: UUID, title: str | None
    ) -> RowMapping:
        """The empty conversation a copy is written into. Uncommitted; the
        caller has already checked the right to create it."""
        return await self._conversations.create(
            workspace_id=workspace_id, owner_user_id=owner_user_id, title=title
        )

    async def write_copied_tree(
        self,
        conversation_id: UUID,
        owner_user_id: UUID,
        turns: Sequence[CopiedTurn],
        current_turn_id: UUID,
    ) -> None:
        """Write copied turns (parents before children) and make
        `current_turn_id` the current one. Uncommitted.

        The database refuses a file link on a finished turn, so a turn with
        files is inserted pending, linked, then given its final status."""
        files = FileService(self._session)
        for turn in turns:
            await self._turns.insert(
                turn_id=turn.id,
                conversation_id=conversation_id,
                parent_turn_id=turn.parent_id,
                role=turn.role,
                status="pending" if turn.file_ids else turn.status,
                content=turn.content,
            )
            if turn.file_ids:
                await files.link_to_turn(turn.id, turn.file_ids)
                await self._turns.set_status(turn_id=turn.id, status=turn.status)
        await self._conversations.update(
            conversation_id=conversation_id,
            owner_user_id=owner_user_id,
            current_turn_id=current_turn_id,
        )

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

    async def get(
        self, *, user: Principal, conversation_id: UUID
    ) -> ConversationResponse:
        row = await self.require_owned(user=user, conversation_id=conversation_id)
        return await self._response(row)

    async def update(
        self, *, user: Principal, conversation_id: UUID, data: ConversationUpdate
    ) -> ConversationResponse:
        row = await self.require_owned(
            user=user, conversation_id=conversation_id, lock=True
        )
        fields = data.model_fields_set
        values: dict[str, Any] = {}
        if data.title is not None:
            values["title"] = data.title
        # Pinning again keeps the original time, so the order does not jump.
        if data.pinned is not None and data.pinned != (row["pinned_at"] is not None):
            values["pinned_at"] = now() if data.pinned else None
        if data.archived is not None and data.archived != (
            row["archived_at"] is not None
        ):
            values["archived_at"] = now() if data.archived else None
        if "folder_id" in fields:
            if data.folder_id is not None:
                await FolderService(self._session).require_owned(
                    user=user,
                    folder_id=data.folder_id,
                    workspace_id=row["workspace_id"],
                )
            values["folder_id"] = data.folder_id
        if values:
            row = await self._conversations.update(
                conversation_id=conversation_id, owner_user_id=user.id, **values
            )
            await self._session.commit()
        return await self._response(row)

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
        row = await self.require_owned(user=user, conversation_id=conversation_id)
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
        return HistoryResponse(
            current_turn_id=leaf,
            data=[
                TurnResponse.model_validate(
                    {
                        **dict(turn),
                        "sibling_ids": tree.siblings(turn["id"]),
                        "work_seconds": turn["metadata"].get("work_seconds"),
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

    async def owned(
        self, *, user: Principal, conversation_id: UUID, lock: bool = False
    ) -> tuple[RowMapping, WorkspaceContext]:
        """Chats are private to their owner (decisions §1), and the owner must
        still belong to the chat's workspace. Anything else looks like 404."""
        row = await self._conversations.get_for_owner(
            conversation_id=conversation_id, owner_user_id=user.id, lock=lock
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
