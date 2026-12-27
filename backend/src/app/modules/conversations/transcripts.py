"""A chat's whole tree, for modules that keep or make another copy of it
(`shares`: snapshots and copies, database phase 1 §8, §9).

The public way in and out of `conversations`, `turns` and `turn_files`. Every
method joins the caller's transaction and never commits: the caller owns it.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID, uuid7

from sqlalchemy.ext.asyncio import AsyncSession

from app.common.principal import Principal
from app.modules.ai.runtime.bundle import AguiMessage
from app.modules.conversations.attachment_repository import AttachmentRepository
from app.modules.conversations.attachments import STORED_FILE_SCHEME
from app.modules.conversations.repository import ConversationRepository
from app.modules.conversations.schemas import ACTIVE_STATUSES
from app.modules.conversations.service import ConversationService
from app.modules.conversations.tree import TurnTree
from app.modules.conversations.turn_repository import TurnRepository
from app.modules.workspaces.schemas import WorkspaceContext


@dataclass(frozen=True)
class TranscriptTurn:
    id: UUID
    parent_turn_id: UUID | None
    role: str
    status: str
    content: list[AguiMessage]
    #: The column for citations and artifacts (database phase 1 §8), kept as
    #: it is; attached files are in `Transcript.files`.
    attachments: list[Any]
    created_at: datetime

    def content_under(
        self, turn_id: UUID, files: Mapping[UUID, UUID]
    ) -> list[AguiMessage]:
        """The AG-UI bundle for a new turn id: the user message takes the new
        id (as stored questions do) and file parts point at `files` (old →
        new); in an answer, tool results naming a file the agent made point
        there too."""
        renamed = {str(old): str(new) for old, new in files.items()}
        if self.role != "user":
            return [_remap_tool_result(message, renamed) for message in self.content]
        (question,) = self.content
        content = question.get("content")
        if isinstance(content, list) and renamed:
            content = [_remap_part(part, renamed) for part in content]
        return [{**question, "id": str(turn_id), "content": content}]


@dataclass(frozen=True)
class Transcript:
    title: str
    #: The branch the owner had open; None only without turns.
    current_turn_id: UUID | None
    #: The whole tree, oldest first: a parent comes before its children.
    turns: Sequence[TranscriptTurn]
    #: (turn id, file id) of every attached file.
    files: Sequence[tuple[UUID, UUID]]

    @property
    def finished(self) -> bool:
        """No answer is running or waiting for the user."""
        return not any(turn.status in ACTIVE_STATUSES for turn in self.turns)


class TranscriptService:
    def __init__(self, session: AsyncSession) -> None:
        self._chats = ConversationService(session)
        self._conversations = ConversationRepository(session)
        self._turns = TurnRepository(session)
        self._attachments = AttachmentRepository(session)

    async def require_owner(self, *, user: Principal, conversation_id: UUID) -> None:
        """403 for a participant, 404 for anyone else."""
        await self._chats.require_owned(user=user, conversation_id=conversation_id)

    async def of_owner(
        self, *, user: Principal, conversation_id: UUID
    ) -> tuple[Transcript, WorkspaceContext]:
        """The chat as it is now, for its owner only (`require_owner`), and the
        workspace it is in. Locked until the caller's transaction ends: no turn
        starts meanwhile."""
        chat, workspace = await self._chats.owned(
            user=user, conversation_id=conversation_id, lock=True
        )
        rows = await self._turns.tree(conversation_id=conversation_id)
        turns = [
            TranscriptTurn(
                id=row["id"],
                parent_turn_id=row["parent_turn_id"],
                role=row["role"],
                status=row["status"],
                content=row["content"],
                attachments=row["attachments"],
                created_at=row["created_at"],
            )
            for row in rows
        ]
        current = chat["current_turn_id"]
        if current is None and turns:
            tree = TurnTree((turn.id, turn.parent_turn_id) for turn in turns)
            current = tree.latest_leaf(turns[0].id)
        return (
            Transcript(
                title=chat["title"],
                current_turn_id=current,
                turns=turns,
                files=await self._attachments.links_of(conversation_id=conversation_id),
            ),
            workspace,
        )

    async def start_copy(
        self, *, workspace_id: UUID, owner_user_id: UUID, title: str
    ) -> UUID:
        """An empty chat to copy into; `finish_copy` fills it. The caller has
        checked that the new owner may create chats in the workspace."""
        chat = await self._conversations.create(
            workspace_id=workspace_id, owner_user_id=owner_user_id, title=title
        )
        return chat["id"]

    async def finish_copy(
        self,
        source: Transcript,
        *,
        conversation_id: UUID,
        owner_user_id: UUID,
        new_file: Mapping[UUID, UUID],
    ) -> None:
        """Insert the turns of `source` under new ids, with `new_file` (old id
        → new id) in place of their files."""
        new_id = {turn.id: UUID(str(uuid7())) for turn in source.turns}
        files_of: dict[UUID, list[UUID]] = {}
        for turn_id, file_id in source.files:
            files_of.setdefault(turn_id, []).append(new_file[file_id])
        for turn in source.turns:
            attached = files_of.get(turn.id, [])
            # Links are refused on terminal rows: stage pending, link, finish.
            await self._turns.insert(
                turn_id=new_id[turn.id],
                conversation_id=conversation_id,
                parent_turn_id=turn.parent_turn_id and new_id[turn.parent_turn_id],
                role=turn.role,
                status="pending" if attached else turn.status,
                content=turn.content_under(new_id[turn.id], new_file),
            )
            if attached:
                await self._attachments.link(turn_id=new_id[turn.id], file_ids=attached)
                await self._turns.set_status(
                    turn_id=new_id[turn.id], status=turn.status
                )
        await self._conversations.update(
            conversation_id=conversation_id,
            owner_user_id=owner_user_id,
            current_turn_id=source.current_turn_id and new_id[source.current_turn_id],
        )


def _remap_tool_result(message: AguiMessage, files: Mapping[str, str]) -> AguiMessage:
    content = message.get("content")
    if not files or message.get("role") != "tool" or not isinstance(content, str):
        return message
    for old, new in files.items():
        content = content.replace(old, new)
    return {**message, "content": content}


def _remap_part(part: dict[str, Any], files: Mapping[str, str]) -> dict[str, Any]:
    old = part.get("id")
    if old not in files:
        return part
    source = {**part["source"], "value": f"{STORED_FILE_SCHEME}{files[old]}"}
    return {**part, "id": files[old], "source": source}
