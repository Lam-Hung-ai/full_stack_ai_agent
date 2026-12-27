"""A chat's whole tree, for modules that keep or make another copy of it
(`shares`: snapshots and copies, database phase 1 §8, §9).

The public way in and out of `conversations`, `turns` and `turn_files`. Every
method joins the caller's transaction and never commits: the caller owns it,
and has authorized the reader or the new owner.
"""

from collections.abc import Mapping, Sequence
from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import RowMapping
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.conversations.attachment_repository import AttachmentRepository
from app.modules.conversations.attachments import STORED_FILE_SCHEME
from app.modules.conversations.repository import ConversationRepository
from app.modules.conversations.turn_repository import TurnRepository


class TranscriptService:
    def __init__(self, session: AsyncSession) -> None:
        self._conversations = ConversationRepository(session)
        self._turns = TurnRepository(session)
        self._attachments = AttachmentRepository(session)

    async def turns(self, *, conversation_id: UUID) -> list[RowMapping]:
        """Every turn of the chat, oldest first."""
        return await self._turns.tree(conversation_id=conversation_id)

    async def attachments(self, *, conversation_id: UUID) -> list[RowMapping]:
        """(turn_id, file row) of every file attached in the chat."""
        return await self._attachments.links_of(conversation_id=conversation_id)

    async def start_copy(
        self, *, workspace_id: UUID, owner_user_id: UUID, title: str
    ) -> RowMapping:
        """An empty chat to copy into; `finish_copy` fills it."""
        return await self._conversations.create(
            workspace_id=workspace_id, owner_user_id=owner_user_id, title=title
        )

    async def finish_copy(
        self,
        *,
        conversation_id: UUID,
        owner_user_id: UUID,
        turns: Sequence[RowMapping],
        attachments: Sequence[RowMapping],
        new_file: Mapping[str, str],
        current_turn_id: UUID,
    ) -> None:
        """Insert `turns` (parents first) under new ids, with `new_file` (old id
        → new id) in place of their files."""
        new_id = {row["id"]: UUID(str(uuid7())) for row in turns}
        files_of: dict[UUID, list[UUID]] = {}
        for link in attachments:
            files_of.setdefault(link["turn_id"], []).append(
                UUID(new_file[str(link["id"])])
            )
        for row in turns:
            attached = files_of.get(row["id"], [])
            # Links are refused on terminal rows: stage pending, link, finish.
            await self._turns.insert(
                turn_id=new_id[row["id"]],
                conversation_id=conversation_id,
                parent_turn_id=new_id.get(row["parent_turn_id"]),
                role=row["role"],
                status="pending" if attached else row["status"],
                content=remap_bundle(row, new_id[row["id"]], new_file),
            )
            if attached:
                await self._attachments.link(
                    turn_id=new_id[row["id"]], file_ids=attached
                )
                await self._turns.set_status(
                    turn_id=new_id[row["id"]], status=row["status"]
                )
        await self._conversations.update(
            conversation_id=conversation_id,
            owner_user_id=owner_user_id,
            current_turn_id=new_id[current_turn_id],
        )


def remap_bundle(
    row: RowMapping | dict[str, Any], turn_id: UUID, files: Mapping[str, str]
) -> list[dict[str, Any]]:
    """A row's AG-UI bundle for a new row id: the user message takes the new
    id (as stored questions do) and file parts point at `files` (old → new);
    in an answer, tool results naming a file the ai made point there too."""
    if row["role"] != "user":
        return [_remap_tool_result(message, files) for message in row["content"]]
    (question,) = row["content"]
    content = question.get("content")
    if isinstance(content, list) and files:
        content = [_remap_part(part, files) for part in content]
    return [{**question, "id": str(turn_id), "content": content}]


def _remap_tool_result(
    message: dict[str, Any], files: Mapping[str, str]
) -> dict[str, Any]:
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
