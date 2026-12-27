"""Files in a chat: attached to a question or made by the agent, read by the
model and downloaded by whoever may read the chat (QD-27, QD-31, QD-39).

`files` stores and renders; this module decides what a turn may carry. A stored
question keeps AG-UI parts that only name each file (`stored-file:<id>`); right
before a turn runs each becomes parts the model can read.
"""

from collections.abc import Sequence
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.common.errors import fail
from app.common.principal import Principal
from app.infrastructure.database.session import SessionFactory
from app.infrastructure.storage.client import ObjectStorage
from app.modules.conversations.attachment_repository import AttachmentRepository
from app.modules.conversations.schemas import MAX_ATTACHMENTS_PER_TURN
from app.modules.conversations.service import ConversationService
from app.modules.files.generation import GeneratedFileError, generate
from app.modules.files.policy import SUPPORTED_TYPES
from app.modules.files.rendering import Part, model_parts, text_part, weight
from app.modules.files.schemas import DownloadResponse, StoredFile
from app.modules.files.service import FileService, discard, put_generated
from app.modules.workspaces.schemas import WorkspaceContext

#: Files the agent may create in one turn; a model in a loop stops here.
MAX_FILES_PER_TURN = 5
#: Bytes of files given to the model in one turn, newest first; older files
#: beyond it are named but not sent again (RR-17). A document counts the
#: pictures of its pages, a workbook its CSV.
MAX_TURN_FILE_BYTES = 20 * 1024 * 1024
#: Pictures (images and document pages) in one turn, under the same rule.
MAX_TURN_IMAGES = 50
#: Scheme of the placeholder source a stored turn keeps for a file: the
#: bytes are fetched again for each turn, presigned URLs are never stored.
STORED_FILE_SCHEME = "stored-file:"


class AttachmentService:
    def __init__(
        self, session: AsyncSession, storage: ObjectStorage | None = None
    ) -> None:
        self._session = session
        self._files = FileService(session, storage)
        self._attachments = AttachmentRepository(session)

    async def for_question(
        self, *, user: Principal, workspace: WorkspaceContext, ids: Sequence[UUID]
    ) -> list[StoredFile]:
        """The files of a question, in the order given."""
        if len(set(ids)) > MAX_ATTACHMENTS_PER_TURN:
            fail(422, "too_many_files", details={"max": MAX_ATTACHMENTS_PER_TURN})
        return await self._files.own_uploads(user=user, workspace=workspace, ids=ids)

    async def download(
        self, *, user: Principal, conversation_id: UUID, file_id: UUID
    ) -> DownloadResponse:
        """A short-lived link to a file of a chat the user may read (its owner or
        a participant); anyone else gets 404."""
        await ConversationService(self._session).require_readable(
            user=user, conversation_id=conversation_id
        )
        attached = await self._attachments.in_conversation(
            conversation_id=conversation_id, file_id=file_id
        )
        files = await self._files.by_ids([file_id]) if attached else []
        if not files:
            fail(404, "file_not_found")
        return self._files.download_link(files[0])


async def resolve_files(
    messages: list[dict[str, Any]],
    *,
    session_factory: SessionFactory,
    storage: ObjectStorage,
) -> list[dict[str, Any]]:
    """Model input for a turn: each stored file part becomes what the model
    can read. Runs inside the turn, after the request's transaction has
    committed."""
    # Newest question first, so the budget keeps the files asked about now.
    ids = list(
        dict.fromkeys(
            UUID(part["id"])
            for message in reversed(messages)
            if _has_parts(message)
            for part in message["content"]
            if _stored(part)
        )
    )
    if not ids:
        return messages
    async with session_factory() as session:
        files = {file.id: file for file in await FileService(session).by_ids(ids)}
    resolved: dict[str, list[Part]] = {}
    budget, pictures = MAX_TURN_FILE_BYTES, MAX_TURN_IMAGES
    for file_id in ids:
        file = files.get(file_id)
        if file is None:
            resolved[str(file_id)] = [text_part("[Tệp đính kèm không còn]")]
            continue
        parts = await model_parts(file, storage) if budget > 0 and pictures > 0 else []
        size, count = weight(parts)
        if not parts or size > budget or count > pictures:
            resolved[str(file_id)] = [_not_sent(file.original_name)]
            continue
        budget, pictures = budget - size, pictures - count
        resolved[str(file_id)] = parts
    return [
        {
            **message,
            "content": [
                item
                for part in message["content"]
                for item in (resolved[part["id"]] if _stored(part) else [part])
            ],
        }
        if _has_parts(message)
        else message
        for message in messages
    ]


async def save_generated(
    *,
    session_factory: SessionFactory,
    storage: ObjectStorage,
    owner_id: UUID,
    workspace_id: UUID,
    assistant_id: UUID,
    name: str,
    fmt: str,
    content: str | None,
    rows: Sequence[Sequence[Any]] | None,
) -> dict[str, Any]:
    """Render, store and attach one file to the running assistant. Returns what
    the tool returns; the client renders a file card from it."""
    async with session_factory() as session:
        made = await AttachmentRepository(session).count(turn_id=assistant_id)
    if made >= MAX_FILES_PER_TURN:
        raise GeneratedFileError(f"mỗi câu trả lời tạo tối đa {MAX_FILES_PER_TURN} tệp")
    file = generate(name, fmt, content, rows)
    stored = await put_generated(storage, workspace_id=workspace_id, file=file)
    try:
        async with session_factory() as session:
            await FileService(session).record(stored, uploaded_by=owner_id)
            await AttachmentRepository(session).link(
                turn_id=assistant_id, file_ids=[stored.id]
            )
            await session.commit()
    except Exception:
        await discard(storage, bucket=stored.bucket, object_key=stored.object_key)
        raise
    return {
        "file_id": str(stored.id),
        "name": stored.name,
        "content_type": stored.content_type,
        "size_bytes": stored.size_bytes,
    }


def file_part(file: StoredFile) -> dict[str, Any]:
    """How a question stores an attached file: an AG-UI media part whose
    source names the file, never its bytes or a presigned URL."""
    kind = SUPPORTED_TYPES[file.content_type].kind
    return {
        "type": "image" if kind == "image" else "document",
        "id": str(file.id),
        "source": {
            "type": "url",
            "value": f"{STORED_FILE_SCHEME}{file.id}",
            "mimeType": file.content_type,
        },
        "metadata": {"filename": file.original_name, "sizeBytes": file.size_bytes},
    }


def _has_parts(message: dict[str, Any]) -> bool:
    return message.get("role") == "user" and isinstance(message.get("content"), list)


def _stored(part: Any) -> bool:
    source = part.get("source") if isinstance(part, dict) else None
    return (
        isinstance(source, dict)
        and str(source.get("value", "")).startswith(STORED_FILE_SCHEME)
        and bool(part.get("id"))
    )


def _not_sent(name: str) -> Part:
    return text_part(
        f"[Tệp đính kèm {name} không gửi kèm lượt này: vượt giới hạn dung lượng"
        " hoặc số ảnh mỗi lượt]"
    )
