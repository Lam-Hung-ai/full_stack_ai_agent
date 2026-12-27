"""Connect: the latest state of a conversation, then its running turn (API §6).

Read only: no model, tool or resume. The stream starts with a snapshot of
the branch holding the active assistant (or the saved branch), taken from
PostgreSQL plus, for a running turn, the live view in Redis; then it replays
the turn's events after the view's watermark until the turn ends. When live
data is missing or has a gap, only the saved snapshot is sent: the client
reloads once the turn is saved (architecture §5, RR-02).
"""

import asyncio
import logging
import time
from collections.abc import AsyncIterator, Sequence
from typing import Any
from uuid import UUID, uuid7

from ag_ui.core import (
    BaseEvent,
    CustomEvent,
    EventType,
    MessagesSnapshotEvent,
    RunFinishedEvent,
    RunStartedEvent,
)
from redis.exceptions import RedisError
from sqlalchemy import RowMapping
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.errors import DomainError
from app.common.principal import Principal
from app.infrastructure.database.session import SessionFactory
from app.modules.ai.runtime.live import LiveStore, LiveView
from app.modules.ai.runtime.runner import TURN_EVENT
from app.modules.conversations.service import ConversationService
from app.modules.conversations.turn_repository import TurnRepository

logger = logging.getLogger(__name__)

LIVE_STATUSES = frozenset({"pending", "running"})
#: Past this, Redis counts as unavailable and only the saved snapshot is sent.
LIVE_VIEW_SECONDS = 5
#: How long the tail waits for an event before checking the turn's owner.
TAIL_BLOCK_MS = 5_000
#: At most this often while events keep coming, the tail checks the viewer may
#: still read the chat; when it waits, it checks after every wait.
RECHECK_SECONDS = 1.0


class ConnectService:
    def __init__(
        self,
        session: AsyncSession,
        *,
        live: LiveStore | None,
        session_factory: SessionFactory,
    ) -> None:
        self._session = session
        self._live = live
        #: The stream outlives the request's session: access is re-read with
        #: its own sessions while it runs.
        self._session_factory = session_factory
        self._turns = TurnRepository(session)

    async def open(
        self, *, user: Principal, conversation_id: UUID
    ) -> AsyncIterator[BaseEvent]:
        """Authorize and read everything from PostgreSQL now; the returned
        stream then needs Redis only."""
        conversation = await ConversationService(self._session).require_readable(
            user=user, conversation_id=conversation_id
        )
        active = await self._turns.get_active(conversation_id=conversation_id)
        leaf = active["id"] if active else conversation["current_turn_id"]
        rows = (
            await self._turns.branch(conversation_id=conversation_id, leaf_id=leaf)
            if leaf
            else []
        )
        # The request's session lives as long as the stream: end the read
        # transaction so its connection goes back to the pool now.
        await self._session.commit()
        view = None
        if active is not None and active["status"] in LIVE_STATUSES:
            view = await self._live_view(active["id"])
        return self._events(user, conversation_id, rows, active, view)

    async def _live_view(self, assistant_id: UUID) -> LiveView | None:
        if self._live is None:
            return None
        try:
            async with asyncio.timeout(LIVE_VIEW_SECONDS):
                view = await self._live.view(assistant_id)
                if view is None and await self._live.owned(assistant_id):
                    view = LiveView([], "0-0", 0)  # waiting for a slot, nothing yet
                if view is None or not await self._live.continues(assistant_id, view):
                    return None
        except RedisError, TimeoutError:
            _log_unavailable(assistant_id)
            return None
        return view

    async def _events(
        self,
        user: Principal,
        conversation_id: UUID,
        rows: Sequence[RowMapping],
        active: RowMapping | None,
        view: LiveView | None,
    ) -> AsyncIterator[BaseEvent]:
        thread_id, run_id = str(conversation_id), str(uuid7())
        yield RunStartedEvent(thread_id=thread_id, run_id=run_id)
        messages: list[dict[str, Any]] = [m for row in rows for m in row["content"]]
        if active is not None:
            yield CustomEvent(
                name=TURN_EVENT,
                value={
                    "conversationId": thread_id,
                    "userTurnId": str(active["parent_turn_id"]),
                    "assistantTurnId": str(active["id"]),
                    "status": active["status"],
                },
            )
        if view is not None:
            messages += view.bundle
        yield MessagesSnapshotEvent.model_validate(
            {"type": EventType.MESSAGES_SNAPSHOT, "messages": messages}
        )
        if active is not None and view is not None and self._live is not None:
            async for event in self._tail(
                user, conversation_id, self._live, active["id"], view
            ):
                if event.type == EventType.RUN_ERROR:
                    yield event
                    return
                if event.type == EventType.RUN_FINISHED:
                    yield event.model_copy(update={"run_id": run_id})
                    return
                yield event
        yield RunFinishedEvent(thread_id=thread_id, run_id=run_id)

    async def _may_read(self, user: Principal, conversation_id: UUID) -> bool:
        """Fresh read of the viewer's access: removed from the chat, left or
        locked out of the organization, or the chat deleted, all mean no."""
        async with self._session_factory() as session:
            try:
                await ConversationService(session).require_readable(
                    user=user, conversation_id=conversation_id
                )
            except DomainError:
                return False
            return True

    async def _tail(
        self,
        user: Principal,
        conversation_id: UUID,
        live: LiveStore,
        assistant_id: UUID,
        view: LiveView,
    ) -> AsyncIterator[BaseEvent]:
        """Events after the watermark up to the turn's end. Stops early when
        nothing arrives and no process owns the turn any more, when Redis stops
        answering (the client then polls until the turn is saved), and as soon as
        the viewer may no longer read the chat (INV-6): their access is checked
        again before what was read is sent, so a revoked viewer gets no more."""
        after = view.watermark
        checked = time.monotonic()
        while True:
            try:
                async with asyncio.timeout(TAIL_BLOCK_MS / 1000 + LIVE_VIEW_SECONDS):
                    entries = await live.read(
                        assistant_id, after, block_ms=TAIL_BLOCK_MS
                    )
                    running = bool(entries) or await live.owned(assistant_id)
            except RedisError, TimeoutError:
                _log_unavailable(assistant_id)
                return
            if not entries or time.monotonic() - checked >= RECHECK_SECONDS:
                if not await self._may_read(user, conversation_id):
                    return
                checked = time.monotonic()
            if not running:
                return
            for entry_id, event in entries:
                after = entry_id
                if event.type == EventType.RUN_STARTED:
                    continue  # this stream has its own run
                yield event
                if event.type in (EventType.RUN_FINISHED, EventType.RUN_ERROR):
                    return


def _log_unavailable(assistant_id: UUID) -> None:
    logger.warning(
        "chat.live_view_unavailable",
        extra={"fields": {"assistant_id": str(assistant_id)}},
    )
