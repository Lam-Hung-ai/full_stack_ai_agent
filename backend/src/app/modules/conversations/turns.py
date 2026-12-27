"""Assistant turns of a conversation: send, edit, regenerate, resume and
stop, and what the runner records when a turn ends (use cases C02 to C06,
T03, T07). Split from `service.py`, which keeps the conversation itself."""

import asyncio
import logging
from collections.abc import Iterable
from dataclasses import dataclass
from functools import partial
from typing import Any
from uuid import UUID, uuid7

from ag_ui.core import BaseEvent, ResumeEntry, RunAgentInput
from langgraph.checkpoint.base import CheckpointTuple
from sqlalchemy import RowMapping
from sqlalchemy.exc import IntegrityError, InterfaceError, OperationalError
from sqlalchemy.exc import TimeoutError as PoolTimeoutError
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.errors import DomainError, fail
from app.common.principal import Principal
from app.infrastructure.database.session import SessionFactory
from app.infrastructure.storage.client import ObjectStorage
from app.modules.ai.agents.registry import DEFAULT_AGENT
from app.modules.ai.memory.checkpoints import drop_checkpoints, durable_saver
from app.modules.ai.models.factory import ready
from app.modules.ai.runtime.bundle import AguiMessage
from app.modules.ai.runtime.runner import Pause, Runner, TurnStatus
from app.modules.ai.runtime.stream import RunStream
from app.modules.ai.tools.catalog import SPECS_BY_NAME, TOOL_RESOURCE
from app.modules.ai.tools.registry import offered, usable
from app.modules.authorization.service import AuthorizationService
from app.modules.conversations import interactions, titles
from app.modules.conversations.attachment_repository import AttachmentRepository
from app.modules.conversations.attachments import (
    AttachmentService,
    file_part,
    resolve_files,
    save_generated,
)
from app.modules.conversations.context import branch_messages
from app.modules.conversations.participants import ParticipantService
from app.modules.conversations.repository import DEFAULT_TITLE, ConversationRepository
from app.modules.conversations.schemas import (
    ACTIVE_STATUSES,
    EditTurn,
    ParticipantsResponse,
    ParticipantsUpdate,
    ResumeTurn,
    SendTurn,
    StopResponse,
    TurnInput,
)
from app.modules.conversations.service import ConversationService
from app.modules.conversations.turn_repository import TurnRepository
from app.modules.files.schemas import StoredFile
from app.modules.llm.catalog import ModelCatalog, ModelChain
from app.modules.llm.crypto import EncryptionUnavailable
from app.modules.workspaces.schemas import WorkspaceContext
from app.modules.workspaces.service import WorkspaceService

logger = logging.getLogger(__name__)

TERMINAL_STATUSES = frozenset({"completed", "failed", "cancelled"})
#: A turn whose current run has not saved its outcome.
UNSAVED_STATUSES = frozenset({"pending", "running"})
#: How long a stop request waits for the turn to save its partial answer.
STOP_WAIT_SECONDS = 5.0
#: Waits between the attempts to save a finished turn. Its answer exists in
#: this process only, so a restart of PostgreSQL or a full pool must not lose
#: it. Together they stay below the default `SHUTDOWN_GRACE_SECONDS`.
SAVE_RETRY_SECONDS = (0.5, 2.0, 5.0)
DATABASE_UNAVAILABLE = (OperationalError, InterfaceError, PoolTimeoutError)
#: Suggested wait before retrying a turn refused for lack of room.
RETRY_AFTER_SECONDS = 5


def _fallback_title(text: str) -> str:
    """First line of the first question, until the model names the chat."""
    return titles.clip(text)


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
        # A busy chat says so before anything about the parent: the second of
        # two senders must learn the chat is busy, even when they answer
        # the running assistant itself. Only an assistant paused for its
        # sender's answer is a bad parent, which `_check_parent` reports.
        active = await self._turns.active_assistant(conversation_id=conversation_id)
        if active is not None and (
            active["id"] != data.parent_turn_id or active["status"] != "requires_action"
        ):
            fail(409, "assistant_active")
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
        answer; the old version and everything under it stay (API §4). Any
        participant may edit anyone's question: the new rows and the run are
        the editor's."""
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
        answer's checkpoint is not continued (API §4). The new answer is the
        clicker's, run with their tools; the question keeps its author."""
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
        conversation, workspace = await self._open(user, conversation_id)
        self._ensure_room()
        target = await self._target(conversation_id, turn_id, "assistant")
        # Only who sent the turn answers its question: it runs with their
        # tools (INV-3). A turn without an author is the owner's.
        if (target["author_user_id"] or conversation["owner_user_id"]) != user.id:
            fail(403, "not_turn_sender")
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
        tools = await self._offered_tools(workspace)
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
        waiting for the user is cancelled with its question (phase 4 §7). Any
        participant who may write stops any turn, the owner's too."""
        await ConversationService(self._session).writer(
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
            # Only read so far. The wait may take seconds, and the turn needs
            # a connection itself to be saved.
            await self._session.commit()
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
        """The user left the workspace's organization (O07) or was locked out of
        it: end the unfinished turns they sent there and every unfinished turn
        in the chats they own. Their requests are refused already; this stops
        model and tool work that nobody may read any more. Commits as it goes:
        call it after the caller's own commit."""
        sent = await self._turns.active_of_author(
            workspace_id=workspace_id, user_id=user_id
        )
        owned = await self._turns.active_of_owner(
            workspace_id=workspace_id, owner_user_id=user_id
        )
        await self._stop_rows({row["id"]: row for row in [*sent, *owned]}.values())

    async def set_participants(
        self, *, user: Principal, conversation_id: UUID, data: ParticipantsUpdate
    ) -> ParticipantsResponse:
        """The owner sets the participants; a turn a removed member sent is
        stopped (what it saved stays in the chat). The list is committed first,
        so whoever started a turn before it is found and stopped here, and
        whoever tries after it is refused."""
        response, removed = await ParticipantService(
            self._session
        ).replace_participants(user=user, conversation_id=conversation_id, data=data)
        if removed:
            active = await self._turns.get_active(conversation_id=conversation_id)
            if active is not None and active["author_user_id"] in removed:
                await self._stop_rows([active])
        return response

    async def _stop_rows(self, rows: Iterable[RowMapping]) -> None:
        """Stop turns one by one, each in its own transaction: stopping one may
        take seconds, and no row stays locked meanwhile."""
        await self._session.commit()
        for target in rows:
            where = await self._runner.stop(target["id"], timeout=STOP_WAIT_SECONDS)
            if where != "orphan":
                continue
            if await self._cancel_in_place(target):
                await self._session.commit()
            else:
                # Claimed meanwhile: stop the process that runs it now.
                await self._session.rollback()
                await self._runner.stop(target["id"], timeout=STOP_WAIT_SECONDS)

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
            await self._session.commit()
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
        """Authorize a turn start (send, edit, regenerate, resume) for the owner
        or a participant who may write. Locked until commit: turns of one chat
        start one at a time, and the participant list is re-read after the
        lock, so a member removed meanwhile is refused."""
        return await ConversationService(self._session).writer(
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
            await AttachmentService(self._session).for_question(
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
            author_user_id=user.id,
        )
        if files:
            await AttachmentRepository(self._session).link(
                turn_id=turn.id, file_ids=[file.id for file in files]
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
                author_user_id=user.id,
            )
        except IntegrityError:
            # Another request started a turn between the check and the insert;
            # the partial unique index allows one active assistant per chat.
            await self._session.rollback()
            fail(409, "assistant_active")
        updates: dict[str, Any] = {"current_turn_id": assistant["id"]}
        if title:
            updates["title"] = title
        # `_open` authorized the caller (owner or participant) under the lock.
        await self._conversations.update(conversation_id=conversation_id, **updates)
        tools = await self._offered_tools(workspace)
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
            logger.error(
                "chat.models_unavailable", extra={"fields": {"reason": str(error)}}
            )
            fail(503, "model_unavailable")
        if not ready(chain):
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
            save = partial(
                self._finalize,
                assistant_id,
                status,
                [*(base_content or []), *bundle],
                base_metadata or {},
                pause,
                resumed=resume_from is not None,
            )
            for delay in SAVE_RETRY_SECONDS:
                try:
                    return await save()
                except DATABASE_UNAVAILABLE:
                    logger.warning(
                        "chat.turn_save_retried",
                        extra={"fields": {"assistant_id": str(assistant_id)}},
                        exc_info=True,
                    )
                    await asyncio.sleep(delay)
            return await save()

        stream = self._runner.start(
            assistant_id=assistant_id,
            run_input=run_input,
            announce={
                "conversationId": str(conversation_id),
                "userTurnId": str(user_turn_id),
                "assistantTurnId": str(assistant_id),
            },
            tools=tools,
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
            workspace_id=workspace.id,
            user_id=user.id,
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
            spec = SPECS_BY_NAME.get(tool_name)
            return spec is not None and usable(
                spec, await AuthorizationService(session).permissions_of(workspace)
            )

    async def _offered_tools(self, workspace: WorkspaceContext) -> frozenset[str]:
        """Tools a turn of this member gets: the grant, every other permission
        the tool's spec needs, and its service configured (`registry`)."""
        return offered(
            SPECS_BY_NAME,
            await AuthorizationService(self._session).permissions_of(workspace),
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
        return await save_generated(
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
                expected=UNSAVED_STATUSES,
            )
            if not saved:
                # Cancelled in place meanwhile, or saved by an attempt whose
                # commit was never confirmed: that outcome stands, and nothing
                # of this one (a new pause) may outlive it.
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


def _content(text: str, files: list[StoredFile]) -> str | list[dict[str, Any]]:
    """A plain question stays a string; with files, AG-UI content parts."""
    if not files:
        return text
    parts: list[dict[str, Any]] = [{"type": "text", "text": text}] if text else []
    return [*parts, *(file_part(file) for file in files)]
