import asyncio
import logging
from collections.abc import AsyncIterator
from dataclasses import dataclass
from functools import partial
from typing import Any
from uuid import UUID

from ag_ui.core import BaseEvent, ResumeEntry, RunAgentInput
from langgraph.checkpoint.base import CheckpointTuple
from sqlalchemy import RowMapping
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from uuid_utils.compat import uuid7

from app.common.dependencies.auth import Principal
from app.common.exceptions.handlers import DomainError, fail
from app.common.schemas.pagination import PageParams, Pagination
from app.common.storage.client import ObjectStorage
from app.config.security import now
from app.database.session import SessionFactory
from app.modules.ai import models as ai_models
from app.modules.ai.agents import DEFAULT_AGENT
from app.modules.ai.memory.checkpoints import drop_checkpoints, durable_saver
from app.modules.ai.runtime.bundle import AguiMessage
from app.modules.ai.runtime.runner import Pause, Runner, TurnStatus
from app.modules.ai.runtime.stream import RunStream
from app.modules.ai.tools import TOOL_RESOURCE, TOOLS
from app.modules.authorization.service import AuthorizationService
from app.modules.conversations import interactions, search, titles
from app.modules.conversations.context import branch_messages
from app.modules.conversations.export import archive_name, export_zip
from app.modules.conversations.repository import (
    DEFAULT_TITLE,
    ConversationRepository,
    TurnRepository,
)
from app.modules.conversations.schemas import (
    ACTIVE_STATUSES,
    ActiveAssistant,
    ConversationCreate,
    ConversationListItem,
    ConversationListResponse,
    ConversationResponse,
    ConversationSearchItem,
    ConversationSearchResponse,
    ConversationSort,
    ConversationUpdate,
    EditTurn,
    HistoryResponse,
    ResumeTurn,
    SendTurn,
    StopResponse,
    TurnInput,
    TurnResponse,
)
from app.modules.conversations.tree import TurnTree
from app.modules.files.generated import save_generated
from app.modules.files.repository import FileRepository
from app.modules.files.service import FileService, file_part, resolve_files
from app.modules.folders.service import FolderService
from app.modules.llm.catalog import ModelCatalog, ModelChain
from app.modules.llm.crypto import EncryptionUnavailable
from app.modules.workspaces.schemas import WorkspaceContext
from app.modules.workspaces.service import WorkspaceService

logger = logging.getLogger(__name__)

TERMINAL_STATUSES = frozenset({"completed", "failed", "cancelled"})
#: How long a stop request waits for the turn to save its partial answer.
STOP_WAIT_SECONDS = 5.0
#: Suggested wait before retrying a turn refused for lack of room.
RETRY_AFTER_SECONDS = 5


def _fallback_title(text: str) -> str:
    """First line of the first question, until the model names the chat."""
    return titles.clip(text)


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
                conversation_id=conversation_id, **values
            )
            await self._session.commit()
        return await self._response(row)

    async def delete(self, *, user: Principal, conversation_id: UUID) -> None:
        await self.require_owned(user=user, conversation_id=conversation_id, lock=True)
        # The trigger revokes the source shares; copies stay (decisions §9).
        await self._conversations.soft_delete(conversation_id=conversation_id)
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


@dataclass(frozen=True)
class StartedTurn:
    user_turn_id: UUID
    assistant_turn_id: UUID
    stream: RunStream


class TurnService:
    """Starts, resumes and stops assistant turns and records their outcome.

    Sending, editing and regenerating differ only in where the new rows hang
    in the tree (database §6); all three end in `_launch`. Resuming continues
    the same assistant row from its stored checkpoint (database phase 4 §7).
    """

    def __init__(
        self,
        session: AsyncSession,
        *,
        runner: Runner,
        session_factory: SessionFactory,
        storage: ObjectStorage | None = None,
    ) -> None:
        self._session = session
        self._runner = runner
        self._session_factory = session_factory
        #: Needed by turns that may carry files (send, edit, regenerate).
        self._storage = storage
        self._conversations = ConversationRepository(session)
        self._turns = TurnRepository(session)

    async def send(
        self, *, user: Principal, conversation_id: UUID, data: SendTurn
    ) -> StartedTurn:
        conversation, workspace = await self._open(user, conversation_id)
        text = _question_text(data.turn)
        await self._check_parent(conversation_id, data.parent_turn_id)
        title = (
            _fallback_title(text or "Tệp đính kèm")
            if conversation["title"] == DEFAULT_TITLE and data.parent_turn_id is None
            else None
        )
        started = await self._ask(
            user,
            workspace,
            conversation_id,
            parent_id=data.parent_turn_id,
            turn=data.turn,
            text=text,
            title=title,
        )
        if title is not None and text:
            titles.name_in_background(
                session_factory=self._session_factory,
                conversation_id=conversation_id,
                current=title,
                question=text,
            )
        return started

    async def edit(
        self,
        *,
        user: Principal,
        conversation_id: UUID,
        turn_id: UUID,
        data: EditTurn,
    ) -> StartedTurn:
        """A new user turn beside the edited one (same parent), then a new
        answer; the old version and everything under it stay (API §4)."""
        _, workspace = await self._open(user, conversation_id)
        text = _question_text(data.turn)
        original = await self._target(conversation_id, turn_id, "user")
        return await self._ask(
            user,
            workspace,
            conversation_id,
            parent_id=original["parent_turn_id"],
            turn=data.turn,
            text=text,
        )

    async def regenerate(
        self, *, user: Principal, conversation_id: UUID, turn_id: UUID
    ) -> StartedTurn:
        """A new answer beside the old one, from the question's branch; the old
        answer's checkpoint is not continued (API §4)."""
        _, workspace = await self._open(user, conversation_id)
        original = await self._target(conversation_id, turn_id, "assistant")
        await self._ensure_idle(conversation_id)
        question_id = original["parent_turn_id"]
        history = await self._turns.branch(
            conversation_id=conversation_id, leaf_id=question_id
        )
        return await self._launch(
            user,
            workspace,
            conversation_id,
            user_turn_id=question_id,
            messages=branch_messages(history),
        )

    async def resume(
        self,
        *,
        user: Principal,
        conversation_id: UUID,
        turn_id: UUID,
        data: ResumeTurn,
    ) -> StartedTurn:
        """Answer what the assistant waits on and continue it (API §5). Every
        check happens before the claim, so a refused answer leaves the turn
        waiting; the claim, the answers and the activity commit together."""
        _, workspace = await self._open(user, conversation_id)
        self._ensure_room()
        target = await self._target(conversation_id, turn_id, "assistant")
        pending = target["metadata"].get("pending_action")
        if target["status"] != "requires_action" or not pending:
            fail(409, "not_waiting")
        if pending.get("graph_version") != DEFAULT_AGENT.version:
            # RR-07: an older graph's checkpoint is not run on a new graph.
            fail(409, "graph_version_changed")
        values = interactions.validate_answers(pending, data.resume)
        authorization = AuthorizationService(self._session)
        for tool_name in sorted(interactions.approved_tools(pending, values)):
            # An approval never stands in for the grant (use case T07).
            await authorization.require(workspace, TOOL_RESOURCE, tool_name)
        stored = await (await durable_saver(self._session)).aget_tuple(
            {"configurable": pending["checkpoint"]}
        )
        if stored is None:
            fail(409, "checkpoint_missing")
        content = interactions.resolve_activities(
            target["content"],
            pending,
            status="answered",
            values=values,
            actor_id=user.id,
        )
        metadata = interactions.resolved_metadata(
            target["metadata"],
            pending,
            status="answered",
            values=values,
            actor_id=user.id,
        )
        claimed = await self._turns.set_status(
            turn_id=turn_id,
            status="running",
            content=content,
            metadata=metadata,
            expected=frozenset({"requires_action"}),
        )
        if not claimed:
            fail(409, "not_waiting")
        question_id = target["parent_turn_id"]
        history = await self._turns.branch(
            conversation_id=conversation_id, leaf_id=question_id
        )
        tools = await authorization.allowed_actions(workspace, TOOL_RESOURCE)
        models = await self._chat_models()
        await self._session.commit()

        # The graph state replays the context and this turn so far; only what
        # the resumed run adds belongs after the stored content.
        known = {m["id"] for row in history for m in row["content"]}
        known.update(m["id"] for m in content)
        return self._run(
            user,
            workspace,
            conversation_id,
            assistant_id=turn_id,
            user_turn_id=question_id,
            tools=tools,
            messages=[],
            resume=interactions.resume_entries(values),
            resume_from=stored,
            known_ids=known,
            models=models,
            base_content=content,
            base_metadata=metadata,
        )

    async def stop(
        self, *, user: Principal, conversation_id: UUID, turn_id: UUID
    ) -> StopResponse:
        """Stop this assistant only (API §7). A finished one is left as is; one
        waiting for the user is cancelled with its question (phase 4 §7)."""
        await ConversationService(self._session).require_owned(
            user=user, conversation_id=conversation_id
        )
        target = await self._target(conversation_id, turn_id, "assistant")
        target = await self._stop_target(conversation_id, target)
        return StopResponse(id=turn_id, status=target["status"])

    async def delete(self, *, user: Principal, conversation_id: UUID) -> None:
        """Delete a chat; a turn still running or waiting in it is stopped
        first, since nobody could open the chat to stop it afterwards."""
        conversations = ConversationService(self._session)
        await conversations.require_owned(user=user, conversation_id=conversation_id)
        await self._stop_active(conversation_id)
        await conversations.delete(user=user, conversation_id=conversation_id)
        # A turn started between the stop and the delete.
        await self._stop_active(conversation_id)

    async def _stop_active(self, conversation_id: UUID) -> None:
        active = await self._turns.active_assistant(conversation_id=conversation_id)
        if active is not None:
            target = await self._target(conversation_id, active["id"], "assistant")
            await self._stop_target(conversation_id, target)

    async def _stop_target(
        self, conversation_id: UUID, target: RowMapping
    ) -> RowMapping:
        """Stop an assistant row; returns it as saved afterwards."""
        turn_id = target["id"]
        # Twice at most: a resume may claim the turn between the read and the
        # cancel, and then a process runs it after all.
        for _ in range(2):
            if target["status"] not in ACTIVE_STATUSES:
                break
            where = await self._runner.stop(turn_id, timeout=STOP_WAIT_SECONDS)
            if where == "orphan":
                # No process runs it: it waits for the user, or a restart
                # orphaned it (RR-01, RR-10). Cancel it in place.
                if await self._cancel_in_place(target):
                    await self._session.commit()
                else:
                    await self._session.rollback()
            elif where == "remote":
                await self._await_end(conversation_id, turn_id)
            target = await self._target(conversation_id, turn_id, "assistant")
            if where != "orphan":
                break
        return target

    async def stop_departed(self, *, workspace_id: UUID, user_id: UUID) -> None:
        """The user left the workspace's organization (O07): end their
        unfinished turns there. Their requests are refused already; this stops
        model and tool work that nobody may read any more."""
        for target in await self._turns.active_of_owner(
            workspace_id=workspace_id, owner_user_id=user_id
        ):
            where = await self._runner.stop(target["id"], timeout=STOP_WAIT_SECONDS)
            if where == "orphan" and not await self._cancel_in_place(target):
                # Claimed meanwhile: stop the process that runs it now.
                await self._runner.stop(target["id"], timeout=STOP_WAIT_SECONDS)
        await self._session.commit()

    def _ensure_room(self) -> None:
        if not self._runner.has_room():
            # Nothing was committed: the client may retry the same request.
            fail(503, "server_busy", headers={"Retry-After": str(RETRY_AFTER_SECONDS)})

    async def _await_end(self, conversation_id: UUID, turn_id: UUID) -> None:
        """Watch the row while another process saves the stopped turn."""
        deadline = asyncio.get_running_loop().time() + STOP_WAIT_SECONDS
        while asyncio.get_running_loop().time() < deadline:
            turn = await self._target(conversation_id, turn_id, "assistant")
            if turn["status"] not in ACTIVE_STATUSES:
                return
            await asyncio.sleep(0.1)

    async def _cancel_in_place(self, target: RowMapping) -> bool:
        """Cancel the row as it was read; False when it changed since (a
        resume claimed it), in which case the caller rolls back."""
        pending = target["metadata"].get("pending_action")
        content = metadata = None
        if pending:
            # The question will never be answered: its checkpoint goes too.
            await drop_checkpoints(self._session, target["id"])
            metadata = interactions.resolved_metadata(
                target["metadata"], pending, status="cancelled"
            )
            if target["status"] == "requires_action":
                content = interactions.resolve_activities(
                    target["content"], pending, status="cancelled"
                )
        return await self._turns.set_status(
            turn_id=target["id"],
            status="cancelled",
            content=content,
            metadata=metadata,
            expected=frozenset({target["status"]}),
        )

    async def _open(
        self, user: Principal, conversation_id: UUID
    ) -> tuple[RowMapping, WorkspaceContext]:
        # Locked until commit: turns of one chat start one at a time.
        return await ConversationService(self._session).owned(
            user=user, conversation_id=conversation_id, lock=True
        )

    async def _target(
        self, conversation_id: UUID, turn_id: UUID, role: str
    ) -> RowMapping:
        turn = await self._turns.get(conversation_id=conversation_id, turn_id=turn_id)
        if turn is None or turn["role"] != role:
            fail(404, "turn_not_found")
        return turn

    async def _ensure_idle(self, conversation_id: UUID) -> None:
        if await self._turns.active_assistant(conversation_id=conversation_id):
            fail(409, "assistant_active")

    async def _ask(
        self,
        user: Principal,
        workspace: WorkspaceContext,
        conversation_id: UUID,
        *,
        parent_id: UUID | None,
        turn: TurnInput,
        text: str,
        title: str | None = None,
    ) -> StartedTurn:
        """Insert the user's question under `parent_id` and answer it."""
        if await self._turns.exists(turn_id=turn.id):
            fail(409, "turn_id_conflict")
        await self._ensure_idle(conversation_id)
        history = (
            await self._turns.branch(conversation_id=conversation_id, leaf_id=parent_id)
            if parent_id
            else []
        )
        files = (
            await FileService(self._session).attachable(
                user=user, workspace=workspace, ids=turn.file_ids
            )
            if turn.file_ids
            else []
        )
        question: list[AguiMessage] = [
            {"id": str(turn.id), "role": "user", "content": _content(text, files)}
        ]
        # With files the row is staged pending: links are refused on terminal
        # turns, and a deferred trigger insists it is completed by commit.
        await self._turns.insert(
            turn_id=turn.id,
            conversation_id=conversation_id,
            parent_turn_id=parent_id,
            role="user",
            status="pending" if files else "completed",
            content=question,
        )
        if files:
            await FileRepository(self._session).link(
                turn_id=turn.id, file_ids=[row["id"] for row in files]
            )
            await self._turns.set_status(turn_id=turn.id, status="completed")
        return await self._launch(
            user,
            workspace,
            conversation_id,
            user_turn_id=turn.id,
            messages=branch_messages(history) + question,
            title=title,
        )

    async def _launch(
        self,
        user: Principal,
        workspace: WorkspaceContext,
        conversation_id: UUID,
        *,
        user_turn_id: UUID,
        messages: list[AguiMessage],
        title: str | None = None,
    ) -> StartedTurn:
        """Insert the pending answer, make it the saved branch, commit, run."""
        self._ensure_room()
        try:
            assistant = await self._turns.insert(
                conversation_id=conversation_id,
                parent_turn_id=user_turn_id,
                role="assistant",
                status="pending",
                content=[],
            )
        except IntegrityError:
            # Another request started a turn between the check and the insert;
            # the partial unique index allows one active assistant per chat.
            await self._session.rollback()
            fail(409, "assistant_active")
        updates: dict[str, Any] = {"current_turn_id": assistant["id"]}
        if title:
            updates["title"] = title
        await self._conversations.update(conversation_id=conversation_id, **updates)
        tools = await AuthorizationService(self._session).allowed_actions(
            workspace, TOOL_RESOURCE
        )
        models = await self._chat_models()
        await self._session.commit()
        return self._run(
            user,
            workspace,
            conversation_id,
            assistant_id=assistant["id"],
            user_turn_id=user_turn_id,
            tools=tools,
            messages=messages,
            models=models,
        )

    async def _chat_models(self) -> ModelChain | None:
        """The models assigned to chat in `/admin/llm` (QD-37). None assigned,
        or a key that cannot be decrypted, stops the turn before anything is
        saved."""
        try:
            chain = await ModelCatalog(self._session).chain("chat")
        except EncryptionUnavailable as error:
            logger.error("Chat models unavailable: %s", error)
            fail(503, "model_unavailable")
        if not ai_models.ready(chain):
            fail(503, "model_not_configured")
        return chain

    def _run(
        self,
        user: Principal,
        workspace: WorkspaceContext,
        conversation_id: UUID,
        *,
        assistant_id: UUID,
        user_turn_id: UUID,
        tools: frozenset[str],
        messages: list[AguiMessage],
        resume: list[ResumeEntry] | None = None,
        resume_from: CheckpointTuple | None = None,
        known_ids: set[str] | None = None,
        base_content: list[AguiMessage] | None = None,
        base_metadata: dict[str, Any] | None = None,
        models: ModelChain | None = None,
    ) -> StartedTurn:
        """Hand a committed turn to the runner."""
        run_input = RunAgentInput.model_validate(
            {
                "threadId": str(conversation_id),
                "runId": str(uuid7()),
                "state": {},
                "messages": messages,
                "tools": [],
                "context": [],
                "forwardedProps": {},
                "resume": resume,
            }
        )

        async def finalize(
            status: TurnStatus, bundle: list[AguiMessage], pause: Pause | None
        ) -> list[BaseEvent]:
            return await self._finalize(
                assistant_id,
                status,
                [*(base_content or []), *bundle],
                base_metadata or {},
                pause,
                resumed=resume_from is not None,
            )

        stream = self._runner.start(
            assistant_id=assistant_id,
            run_input=run_input,
            announce={
                "conversationId": str(conversation_id),
                "userTurnId": str(user_turn_id),
                "assistantTurnId": str(assistant_id),
            },
            tools=tools.intersection(TOOLS),
            tool_guard=partial(self._tool_allowed, user.id, workspace.id),
            file_sink=partial(self._save_file, user.id, workspace.id, assistant_id)
            if self._storage is not None
            else None,
            on_running=lambda: self._record(assistant_id, "running"),
            finalize=finalize,
            known_ids=known_ids,
            resume_from=resume_from,
            models=models,
            # A resumed turn continues from its checkpoint, which already holds
            # the files it was given.
            prepare=self._with_files if resume_from is None else None,
            log_fields={"workspace_id": str(workspace.id), "user_id": str(user.id)},
        )
        return StartedTurn(user_turn_id, assistant_id, stream)

    async def _with_files(self, run_input: RunAgentInput) -> RunAgentInput:
        """Give the model the bytes of attached files (inside the turn)."""
        messages = [
            message.model_dump(by_alias=True, exclude_none=True)
            for message in run_input.messages
        ]
        if self._storage is None:
            return run_input
        resolved = await resolve_files(
            messages, session_factory=self._session_factory, storage=self._storage
        )
        if resolved is messages:
            return run_input
        return RunAgentInput.model_validate(
            {**run_input.model_dump(by_alias=True), "messages": resolved}
        )

    async def _check_parent(
        self, conversation_id: UUID, parent_id: UUID | None
    ) -> None:
        if parent_id is None:
            # A null parent starts the tree; later roots come from edits.
            if await self._turns.has_any(conversation_id=conversation_id):
                fail(409, "parent_required")
            return
        parent = await self._turns.get(
            conversation_id=conversation_id, turn_id=parent_id
        )
        if (
            parent is None
            or parent["role"] != "assistant"
            or parent["status"] not in TERMINAL_STATUSES
        ):
            fail(409, "invalid_parent")

    async def _tool_allowed(
        self, user_id: UUID, workspace_id: UUID, tool_name: str
    ) -> bool:
        """Checked right before each tool call, on fresh data: membership or a
        grant may have been revoked since the turn started."""
        async with self._session_factory() as session:
            try:
                workspace = await WorkspaceService(session).context(
                    user_id=user_id, workspace_id=workspace_id
                )
            except DomainError:
                return False
            return await AuthorizationService(session).can(
                workspace, TOOL_RESOURCE, tool_name
            )

    async def _save_file(
        self,
        owner_id: UUID,
        workspace_id: UUID,
        assistant_id: UUID,
        name: str,
        fmt: str,
        content: str | None,
        rows: list[list[Any]] | None,
    ) -> dict[str, Any]:
        """A file the ai creates in the turn, attached to its answer (D06)."""
        assert self._storage is not None
        saved = await save_generated(
            session_factory=self._session_factory,
            storage=self._storage,
            owner_id=owner_id,
            workspace_id=workspace_id,
            assistant_id=assistant_id,
            name=name,
            fmt=fmt,
            content=content,
            rows=rows,
        )
        return saved.as_result()

    async def _record(self, assistant_id: UUID, status: str) -> None:
        """Runs in the turn's task, after the request ended: its own session."""
        async with self._session_factory() as session:
            await TurnRepository(session).set_status(
                turn_id=assistant_id, status=status
            )
            await session.commit()

    async def _finalize(
        self,
        assistant_id: UUID,
        status: TurnStatus,
        content: list[AguiMessage],
        metadata: dict[str, Any],
        pause: Pause | None,
        *,
        resumed: bool = False,
    ) -> list[BaseEvent]:
        """Save the outcome. A pause stores its checkpoint, the waiting
        activities and `pending_action` in one transaction (phase 4 §6) and
        returns the activities to announce once that has committed. A resumed
        turn drops the checkpoint it came from in that transaction too: once
        it ends or pauses anew, nothing resumes from the old one (RR-16)."""
        metadata = {k: v for k, v in metadata.items() if k != "pending_action"}
        events: list[BaseEvent] = []
        async with self._session_factory() as session:
            if resumed:
                await drop_checkpoints(session, assistant_id)
            if pause is not None:
                saver = await durable_saver(session)
                pending = interactions.new_pending_action(
                    checkpoint=await pause.saver.export(saver, pause.thread_id),
                    interrupts=pause.interrupts,
                    graph_version=DEFAULT_AGENT.version,
                )
                activities = interactions.waiting_activities(pending)
                content = [*content, *activities]
                metadata["pending_action"] = pending
                events = interactions.activity_events(activities)
            repository = TurnRepository(session)
            # Working time adds up run by run, so a pause waiting for the
            # user does not count as work.
            ran = await repository.running_seconds(turn_id=assistant_id)
            if ran is not None:
                metadata["work_seconds"] = round(
                    float(metadata.get("work_seconds") or 0) + ran, 1
                )
            saved = await repository.set_status(
                turn_id=assistant_id,
                status=status,
                content=content,
                metadata=metadata,
            )
            if not saved:
                # Cancelled in place meanwhile: that outcome stands, and
                # nothing of this run (a new pause) may outlive it.
                await session.rollback()
                return []
            await session.commit()
        return events


def _question_text(turn: TurnInput) -> str:
    """The question's text; it may be empty when files carry the question."""
    text = turn.text.strip()
    if not text and not turn.file_ids:
        fail(422, "empty_turn")
    return text


def _content(text: str, files: list[RowMapping]) -> str | list[dict[str, Any]]:
    """A plain question stays a string; with files, AG-UI content parts."""
    if not files:
        return text
    parts: list[dict[str, Any]] = [{"type": "text", "text": text}] if text else []
    return [*parts, *(file_part(row) for row in files)]
