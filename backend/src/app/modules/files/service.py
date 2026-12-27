"""Stored files: presigned upload, verified completion, links and copies
(AGENTS §17.6, database phase 2 §7, QD-27).

A file is recorded in `stored_files` only once `complete` has checked the
bytes, under its final key. Until something refers to it, the workspace in that
key and `uploaded_by` say who may attach it. What a file is attached to, and so
who may read it, belongs to the module that attaches it.
"""

import hashlib
import logging
from collections.abc import Collection, Sequence
from dataclasses import dataclass
from datetime import timedelta
from uuid import UUID, uuid7

from sqlalchemy import RowMapping
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.clock import now
from app.common.errors import fail
from app.common.principal import Principal
from app.config.settings import get_settings
from app.infrastructure.storage.client import ObjectStorage
from app.infrastructure.storage.exceptions import (
    ObjectNotFoundError,
    ObjectStorageError,
)
from app.infrastructure.storage.file_types import extension_of
from app.modules.authorization.service import AuthorizationService
from app.modules.files.generation import GeneratedFile
from app.modules.files.policy import (
    MAX_FILE_BYTES,
    SUPPORTED_TYPES,
    SupportedType,
    file_key,
    upload_key,
)
from app.modules.files.repository import FileRepository
from app.modules.files.schemas import (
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


@dataclass(frozen=True)
class StoredObject:
    """An object written under its final key, not recorded yet."""

    id: UUID
    bucket: str
    object_key: str
    name: str
    content_type: str
    size_bytes: int
    checksum_sha256: str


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
        supported = _accepted(data)
        file_id = UUID(str(uuid7()))
        try:
            request = self._storage.create_upload_request(
                bucket=get_settings().storage_bucket,
                object_key=upload_key(
                    workspace_id=workspace.id, user_id=user.id, file_id=file_id
                ),
                content_type=supported.type.mime,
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
        object, only write one that a crash between the two left out; the
        temporary object goes either way."""
        await AuthorizationService(self._session).require(workspace, *UPLOAD_PERMISSION)
        supported = _accepted(data)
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
                content = await self._verified_bytes(bucket, temporary, data, supported)
            except ObjectStorageError:
                fail(503, "storage_unavailable")
            checksum = hashlib.sha256(content).hexdigest()
            unwritten = None
            try:
                row = await self._files.add(
                    id=file_id,
                    bucket=bucket,
                    object_key=final,
                    original_name=data.original_name,
                    content_type=supported.type.mime,
                    visibility="private",
                    size_bytes=len(content),
                    checksum_sha256=checksum,
                    uploaded_by=user.id,
                )
                await self._session.commit()
            except IntegrityError:
                # Completed already: that row owns the final object, keep it.
                await self._session.rollback()
                unwritten = await self._unwritten(
                    file_id=file_id, user=user, object_key=final, checksum=checksum
                )
                if unwritten is None:
                    fail(409, "upload_completed")
                row = unwritten
            try:
                await self._storage.put_object(
                    bucket=row["bucket"],
                    object_key=final,
                    content_type=supported.type.mime,
                    body=content,
                )
            except ObjectStorageError:
                # A row from an earlier call stays: a turn may refer to it.
                if unwritten is None:
                    await self._files.remove(file_id=file_id)
                    await self._session.commit()
                fail(503, "storage_unavailable")
        finally:
            await discard(self._storage, bucket=bucket, object_key=temporary)
        return file_response(row)

    async def _unwritten(
        self, *, file_id: UUID, user: Principal, object_key: str, checksum: str
    ) -> RowMapping | None:
        """The user's recorded file of these same bytes when its object is
        missing: the process died after the row, before the object."""
        row = next(iter(await self._files.by_ids([file_id])), None)
        await self._session.commit()
        if (
            row is None
            or row["uploaded_by"] != user.id
            or row["object_key"] != object_key
            or row["checksum_sha256"] != checksum
        ):
            return None
        try:
            await self._storage.head_object(bucket=row["bucket"], object_key=object_key)
        except ObjectNotFoundError:
            return row
        except ObjectStorageError:
            fail(503, "storage_unavailable")
        return None

    async def own_uploads(
        self, *, user: Principal, workspace: WorkspaceContext, ids: Sequence[UUID]
    ) -> list[RowMapping]:
        """The files of `ids`, in that order: each must be the user's own upload
        in this workspace."""
        unique = list(dict.fromkeys(ids))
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

    async def by_ids(self, ids: Collection[UUID]) -> list[RowMapping]:
        """Live files among `ids`; the caller has checked who may read them."""
        return await self._files.by_ids(ids)

    def download_link(self, row: RowMapping) -> DownloadResponse:
        """A short-lived link to a stored file. Authorization is the caller's:
        only the module a file is attached to knows who may read it."""
        supported = SUPPORTED_TYPES.get(row["content_type"])
        try:
            request = self._storage.create_download_request(
                bucket=row["bucket"],
                object_key=row["object_key"],
                filename=row["original_name"],
                # Pictures show in the page; anything else downloads.
                inline=supported is not None and supported.kind == "image",
            )
        except ObjectStorageError:
            fail(503, "storage_unavailable")
        return DownloadResponse(
            url=request.url, expires_at=now() + timedelta(seconds=request.expires_in)
        )

    async def record(self, stored: StoredObject, *, uploaded_by: UUID) -> None:
        """Record an object `put_generated` wrote. Joins the caller's
        transaction: the caller attaches the file and commits."""
        await self._files.add(
            id=stored.id,
            bucket=stored.bucket,
            object_key=stored.object_key,
            original_name=stored.name,
            content_type=stored.content_type,
            visibility="private",
            size_bytes=stored.size_bytes,
            checksum_sha256=stored.checksum_sha256,
            uploaded_by=uploaded_by,
        )

    async def reserve_copy(
        self, source: RowMapping, *, workspace_id: UUID, uploaded_by: UUID
    ) -> UUID:
        """A new file row and key for a copy of `source`; the bytes follow. Joins
        the caller's transaction: the caller commits."""
        file_id = UUID(str(uuid7()))
        await self._files.add(
            id=file_id,
            bucket=source["bucket"],
            object_key=file_key(workspace_id=workspace_id, file_id=file_id),
            original_name=source["original_name"],
            content_type=source["content_type"],
            visibility="private",
            size_bytes=source["size_bytes"],
            checksum_sha256=source["checksum_sha256"],
            uploaded_by=uploaded_by,
        )
        return file_id

    async def _verified_bytes(
        self, bucket: str, key: str, data: UploadCreate, supported: SupportedType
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
        if not supported.type.matches(content):
            fail(415, "file_content_mismatch")
        return content


def _accepted(data: UploadCreate) -> SupportedType:
    """A supported type whose extension matches; the bytes are checked later."""
    supported = SUPPORTED_TYPES.get(data.content_type.split(";")[0].strip().lower())
    if supported is None or extension_of(data.original_name) not in (
        supported.type.extensions
    ):
        fail(415, "unsupported_file_type")
    return supported


def file_response(row: RowMapping) -> FileResponse:
    return FileResponse(
        id=row["id"],
        original_name=row["original_name"],
        content_type=row["content_type"],
        size_bytes=row["size_bytes"],
        kind=SUPPORTED_TYPES[row["content_type"]].kind,
    )


async def put_generated(
    storage: ObjectStorage, *, workspace_id: UUID, file: GeneratedFile
) -> StoredObject:
    """Store rendered bytes. Bytes go before the row: a row without its object
    would break a chat, an object without a row only costs storage."""
    file_id = UUID(str(uuid7()))
    stored = StoredObject(
        id=file_id,
        bucket=get_settings().storage_bucket,
        object_key=file_key(workspace_id=workspace_id, file_id=file_id),
        name=file.name,
        content_type=file.content_type,
        size_bytes=len(file.body),
        checksum_sha256=hashlib.sha256(file.body).hexdigest(),
    )
    await storage.put_object(
        bucket=stored.bucket,
        object_key=stored.object_key,
        content_type=stored.content_type,
        body=file.body,
    )
    return stored


async def discard(storage: ObjectStorage, *, bucket: str, object_key: str) -> None:
    try:
        await storage.delete_object(bucket=bucket, object_key=object_key)
    except ObjectStorageError:
        # Storage lifecycle on private/temp/ removes what is left (RR-17).
        logger.warning(
            "chat.object_delete_failed", extra={"fields": {"object_key": object_key}}
        )
