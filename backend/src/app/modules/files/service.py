"""Chat files: presigned upload, verified completion, attachment and download
(AGENTS §17.6, database phase 2 §7, QD-27).

A file is recorded in `stored_files` only once `complete` has checked the
bytes, under its final key. Until a turn links it, the workspace in that
key and `uploaded_by` say who may attach it; once linked, the database keeps
it within that owner and workspace.
"""

import hashlib
import logging
from collections.abc import Collection, Sequence
from datetime import timedelta
from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import RowMapping
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.exceptions.handlers import fail
from app.common.principal import Principal
from app.common.storage.client import ObjectStorage
from app.common.storage.exceptions import ObjectNotFoundError, ObjectStorageError
from app.common.storage.file_types import extension_of
from app.config.security import now
from app.config.settings import get_settings
from app.modules.authorization.service import AuthorizationService
from app.modules.files.policy import (
    CHAT_FILE_TYPES,
    MAX_ATTACHMENTS_PER_TURN,
    MAX_FILE_BYTES,
    STORED_FILE_SCHEME,
    ChatFileType,
    file_key,
    upload_key,
)
from app.modules.files.repository import FileRepository
from app.modules.files.schemas import (
    CopySource,
    DownloadResponse,
    FileResponse,
    PresignedUpload,
    UploadCreate,
    UploadResponse,
)
from app.modules.workspaces.schemas import WorkspaceContext

logger = logging.getLogger(__name__)

#: Attaching a file is part of chatting in the workspace.
UPLOAD_PERMISSION = ("conversation", "create")


class FileService:
    def __init__(
        self,
        session: AsyncSession,
        storage: ObjectStorage | None = None,
        repository: FileRepository | None = None,
    ) -> None:
        self._session = session
        self._storage_adapter = storage
        self._files = repository or FileRepository(session)

    @property
    def _storage(self) -> ObjectStorage:
        """Only uploads and downloads touch storage; attaching does not."""
        if self._storage_adapter is None:
            raise RuntimeError("FileService needs object storage for this call")
        return self._storage_adapter

    async def create_upload(
        self, *, user: Principal, workspace: WorkspaceContext, data: UploadCreate
    ) -> UploadResponse:
        await AuthorizationService(self._session).require(workspace, *UPLOAD_PERMISSION)
        chat_type = _accepted(data)
        file_id = UUID(str(uuid7()))
        try:
            request = self._storage.create_upload_request(
                bucket=get_settings().storage_bucket,
                object_key=upload_key(
                    workspace_id=workspace.id, user_id=user.id, file_id=file_id
                ),
                content_type=chat_type.type.mime,
            )
        except ObjectStorageError:
            fail(503, "storage_unavailable")
        return UploadResponse(
            file_id=file_id,
            upload=PresignedUpload(
                url=request.url,
                method=request.method,
                headers=request.headers,
                expires_at=now() + timedelta(seconds=request.expires_in),
            ),
        )

    async def complete(
        self,
        *,
        user: Principal,
        workspace: WorkspaceContext,
        file_id: UUID,
        data: UploadCreate,
    ) -> FileResponse:
        """Check the uploaded bytes against what was declared, record the file
        and write those same bytes to the final key. The row is committed
        before the write, so a second `complete` can never overwrite a recorded
        object; the temporary object goes either way."""
        await AuthorizationService(self._session).require(workspace, *UPLOAD_PERMISSION)
        chat_type = _accepted(data)
        # No transaction stays open across storage calls (AGENTS §19).
        await self._session.commit()
        bucket = get_settings().storage_bucket
        temporary = upload_key(
            workspace_id=workspace.id, user_id=user.id, file_id=file_id
        )
        final = file_key(workspace_id=workspace.id, file_id=file_id)
        try:
            try:
                # The browser may PUT again while this reads: only the bytes
                # checked here are stored, never the temporary object itself.
                content = await self._verified_bytes(bucket, temporary, data, chat_type)
            except ObjectStorageError:
                fail(503, "storage_unavailable")
            try:
                row = await self._files.add(
                    id=file_id,
                    bucket=bucket,
                    object_key=final,
                    original_name=data.original_name,
                    content_type=chat_type.type.mime,
                    visibility="private",
                    size_bytes=len(content),
                    checksum_sha256=hashlib.sha256(content).hexdigest(),
                    uploaded_by=user.id,
                )
                await self._session.commit()
            except IntegrityError:
                # Completed already: that row owns the final object, keep it.
                await self._session.rollback()
                fail(409, "upload_completed")
            try:
                await self._storage.put_object(
                    bucket=bucket,
                    object_key=final,
                    content_type=chat_type.type.mime,
                    body=content,
                )
            except ObjectStorageError:
                await self._files.remove(file_id=file_id)
                await self._session.commit()
                fail(503, "storage_unavailable")
        finally:
            await self._discard(bucket, temporary)
        return file_response(row)

    async def attachable(
        self, *, user: Principal, workspace: WorkspaceContext, ids: Sequence[UUID]
    ) -> list[RowMapping]:
        """The files of a question, in the order given: each must be the
        user's own upload in this workspace."""
        unique = list(dict.fromkeys(ids))
        if len(unique) > MAX_ATTACHMENTS_PER_TURN:
            fail(422, "too_many_files", details={"max": MAX_ATTACHMENTS_PER_TURN})
        rows = {row["id"]: row for row in await self._files.by_ids(unique)}
        for file_id in unique:
            row = rows.get(file_id)
            if (
                row is None
                or row["uploaded_by"] != user.id
                or row["object_key"]
                != file_key(workspace_id=workspace.id, file_id=file_id)
            ):
                fail(422, "invalid_file", details={"file_id": str(file_id)})
        return [rows[file_id] for file_id in unique]

    async def link_to_turn(self, turn_id: UUID, file_ids: Collection[UUID]) -> None:
        """Attach files to a turn that is not terminal yet (the database
        refuses a link on a finished turn). Uncommitted."""
        await self._files.link(turn_id=turn_id, file_ids=file_ids)

    async def links_of(self, conversation_id: UUID) -> list[RowMapping]:
        """(turn_id, file row) of every file attached in the conversation."""
        return await self._files.links_of(conversation_id=conversation_id)

    async def private_by_ids(self, ids: Collection[UUID]) -> list[RowMapping]:
        """Live private files among `ids`; callers check whose they are."""
        return await self._files.by_ids(ids)

    async def add_copy_of(
        self, source: CopySource, workspace_id: UUID, uploaded_by: UUID
    ) -> UUID:
        """Record a new private file in `workspace_id` that is a copy of
        `source` (new id, its own object key); returns the new id. The bytes
        are copied by the caller. Uncommitted."""
        file_id = UUID(str(uuid7()))
        await self._files.add(
            id=file_id,
            bucket=source.bucket,
            object_key=file_key(workspace_id=workspace_id, file_id=file_id),
            original_name=source.original_name,
            content_type=source.content_type,
            visibility="private",
            size_bytes=source.size_bytes,
            checksum_sha256=source.checksum_sha256,
            uploaded_by=uploaded_by,
        )
        return file_id

    async def conversation_file_link(
        self, conversation_id: UUID, file_id: UUID
    ) -> DownloadResponse:
        """A short-lived link to a file of a conversation.

        Precondition: the caller has already checked, with
        `ConversationService.require_owned`, that the user owns the
        conversation. This method does not check it."""
        row = await self._files.in_conversation(
            conversation_id=conversation_id, file_id=file_id
        )
        if row is None:
            fail(404, "file_not_found")
        chat_type = CHAT_FILE_TYPES.get(row["content_type"])
        try:
            request = self._storage.create_download_request(
                bucket=row["bucket"],
                object_key=row["object_key"],
                filename=row["original_name"],
                # Pictures show in the chat; anything else downloads.
                inline=chat_type is not None and chat_type.kind == "image",
            )
        except ObjectStorageError:
            fail(503, "storage_unavailable")
        return DownloadResponse(
            url=request.url, expires_at=now() + timedelta(seconds=request.expires_in)
        )

    async def _verified_bytes(
        self, bucket: str, key: str, data: UploadCreate, chat_type: ChatFileType
    ) -> bytes:
        try:
            head = await self._storage.head_object(bucket=bucket, object_key=key)
        except ObjectNotFoundError:
            fail(409, "upload_missing")
        if head.size_bytes != data.size_bytes or head.size_bytes > MAX_FILE_BYTES:
            fail(422, "upload_size_mismatch")
        content = await self._storage.read_object(
            bucket=bucket, object_key=key, max_bytes=MAX_FILE_BYTES
        )
        if not chat_type.type.matches(content):
            fail(415, "file_content_mismatch")
        return content

    async def _discard(self, bucket: str, key: str) -> None:
        try:
            await self._storage.delete_object(bucket=bucket, object_key=key)
        except ObjectStorageError:
            # Storage lifecycle on private/temp/ removes what is left (RR-17).
            logger.warning(
                "chat.object_delete_failed", extra={"fields": {"object_key": key}}
            )


def _accepted(data: UploadCreate) -> ChatFileType:
    """A supported type whose extension matches; the bytes are checked later."""
    chat_type = CHAT_FILE_TYPES.get(data.content_type.split(";")[0].strip().lower())
    if chat_type is None or extension_of(data.original_name) not in (
        chat_type.type.extensions
    ):
        fail(415, "unsupported_file_type")
    return chat_type


def file_response(row: RowMapping) -> FileResponse:
    return FileResponse(
        id=row["id"],
        original_name=row["original_name"],
        content_type=row["content_type"],
        size_bytes=row["size_bytes"],
        kind=CHAT_FILE_TYPES[row["content_type"]].kind,
    )


def file_part(row: RowMapping) -> dict[str, Any]:
    """How a question stores an attached file: an AG-UI media part whose
    source names the file, never its bytes or a presigned URL."""
    kind = CHAT_FILE_TYPES[row["content_type"]].kind
    return {
        "type": "image" if kind == "image" else "document",
        "id": str(row["id"]),
        "source": {
            "type": "url",
            "value": f"{STORED_FILE_SCHEME}{row['id']}",
            "mimeType": row["content_type"],
        },
        "metadata": {"filename": row["original_name"], "sizeBytes": row["size_bytes"]},
    }
