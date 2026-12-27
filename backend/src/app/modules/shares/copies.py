"""Continue a shared chat as one's own copy (O04; database phase 1 §9, §13).

The copy is a new conversation with new turn and file ids and new
objects holding copied bytes; it stays hidden (`can_read_conversation`)
until its job completes. The job is tied to one snapshot version and to the
caller's `client_request_id`, so a retry finishes the same copy. Bytes are
copied server-side in the request under a lease (no worker yet, QD-15,
QD-28); a request that loses the lease cannot record a copy.
"""

import logging
from datetime import timedelta
from uuid import UUID, uuid7

from sqlalchemy import RowMapping
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.clock import now
from app.common.errors import DomainError, fail
from app.common.principal import Principal
from app.infrastructure.database.session import SessionFactory
from app.infrastructure.storage.client import ObjectStorage
from app.infrastructure.storage.exceptions import ObjectStorageError
from app.modules.authorization.service import AuthorizationService
from app.modules.conversations.transcripts import (
    Transcript,
    TranscriptService,
    TranscriptTurn,
)
from app.modules.files.service import FileService
from app.modules.shares.repository import ShareRepository
from app.modules.shares.schemas import CopyRequest, CopyResponse
from app.modules.shares.service import ShareService
from app.modules.workspaces.schemas import WorkspaceContext
from app.modules.workspaces.service import WorkspaceService

logger = logging.getLogger(__name__)

LEASE_SECONDS = 120
PURGE_BATCH = 100


class CopyService:
    def __init__(self, session: AsyncSession, storage: ObjectStorage) -> None:
        self._session = session
        self._storage = storage
        self._shares = ShareRepository(session)

    async def copy(
        self, *, user: Principal, token: str, data: CopyRequest
    ) -> CopyResponse:
        share = await ShareService(self._session).readable(user=user, token=token)
        job = await self._shares.job(
            requested_by=user.id, client_request_id=data.client_request_id
        )
        if job is not None and job["snapshot_id"] != share["current_snapshot_id"]:
            # Same request id for another copy (phase 1 §9): refuse, never merge.
            fail(409, "copy_request_conflict")
        if job is None:
            job = await self._prepare(user, share, data.client_request_id)
        if job["status"] != "completed":
            await self._copy_bytes(user, share, job)
        return CopyResponse(
            conversation_id=job["target_conversation_id"],
            workspace_id=job["target_workspace_id"],
        )

    async def _prepare(
        self, user: Principal, share: RowMapping, client_request_id: str
    ) -> RowMapping:
        """One transaction: the empty target, its job, the remapped tree and
        a new object (key reserved, bytes pending) for every file."""
        workspace = await self._target_workspace(user, share)
        await AuthorizationService(self._session).require(
            workspace, "conversation", "create"
        )
        snapshot_id = share["current_snapshot_id"]
        transcripts = TranscriptService(self._session)
        target = await transcripts.start_copy(
            workspace_id=workspace.id, owner_user_id=user.id, title=share["title"]
        )
        # The job comes before any payload (guard_copy_scope).
        job = await self._shares.add_job(
            requested_by=user.id,
            snapshot_id=snapshot_id,
            target_workspace_id=workspace.id,
            target_conversation_id=target,
            client_request_id=client_request_id,
        )
        files = FileService(self._session)
        source = Transcript(
            title=share["title"],
            current_turn_id=share["current_turn_id"],
            turns=[
                TranscriptTurn(
                    id=row["id"],
                    parent_turn_id=row["parent_turn_id"],
                    role=row["role"],
                    status=row["status"],
                    content=row["content"],
                    attachments=row["attachments"],
                    created_at=row["original_created_at"],
                )
                for row in await self._shares.snapshot_turns(snapshot_id=snapshot_id)
            ],
            files=await self._shares.snapshot_file_links(snapshot_id=snapshot_id),
        )
        new_file = {
            file.id: await files.reserve_copy(
                file, workspace_id=workspace.id, uploaded_by=user.id
            )
            for file in await files.by_ids({file_id for _, file_id in source.files})
        }
        await self._shares.add_copy_files(
            job_id=job["id"], pairs=list(new_file.items())
        )
        await transcripts.finish_copy(
            source,
            conversation_id=target,
            owner_user_id=user.id,
            new_file=new_file,
        )
        await self._session.commit()
        return job

    async def _copy_bytes(
        self, user: Principal, share: RowMapping, job: RowMapping
    ) -> None:
        lease = UUID(str(uuid7()))
        if not await self._shares.claim(
            job_id=job["id"], lease_token=lease, seconds=LEASE_SECONDS
        ):
            await self._session.rollback()
            fail(409, "copy_in_progress")
        await self._session.commit()
        pending = await self._shares.pending_copies(job_id=job["id"])
        files = {
            file.id: file
            for file in await FileService(self._session).by_ids(
                {file_id for pair in pending for file_id in pair}
            )
        }
        # No transaction stays open across storage calls (AGENTS §19).
        await self._session.commit()
        try:
            for source_id, target_id in pending:
                source, target = files[source_id], files[target_id]
                await self._storage.copy_object(
                    source_bucket=source.bucket,
                    source_key=source.object_key,
                    destination_bucket=target.bucket,
                    destination_key=target.object_key,
                )
                if not await self._shares.mark_copied(
                    job_id=job["id"],
                    lease_token=lease,
                    target_file_id=target_id,
                ):
                    fail(409, "copy_in_progress")
                await self._session.commit()
        except ObjectStorageError:
            await self._shares.finish(
                job_id=job["id"], lease_token=lease, status="failed", error="storage"
            )
            await self._session.commit()
            fail(503, "storage_unavailable")
        # Finalize under the share's rules as they are now (phase 1 §13).
        if not await self._shares.can_read(user_id=user.id, share_id=share["id"]):
            await self._shares.finish(
                job_id=job["id"], lease_token=lease, status="cancelled"
            )
            await self._session.commit()
            fail(404, "share_not_found")
        if not await self._shares.finish(
            job_id=job["id"], lease_token=lease, status="completed"
        ):
            fail(409, "copy_in_progress")
        await self._session.commit()

    async def _target_workspace(
        self, user: Principal, share: RowMapping
    ) -> WorkspaceContext:
        """Public → the reader's personal workspace; organization → that
        organization's workspace (never across the two, phase 1 §7)."""
        workspaces = WorkspaceService(self._session)
        if share["mode"] == "public":
            return await workspaces.personal_context(user_id=user.id)
        try:
            return await workspaces.organization_context(
                user_id=user.id, organization_id=share["organization_id"]
            )
        except DomainError:
            # The same answer as for an unknown link: it reveals nothing.
            fail(404, "share_not_found")


async def purge_abandoned_copies(
    *, session_factory: SessionFactory, storage: ObjectStorage, older_than: timedelta
) -> int:
    """Give up on copies left unfinished for `older_than` and delete the
    bytes of every cancelled copy; returns how many jobs were purged (RR-18).

    A cancelled copy never becomes readable, but its rows stay: turns are
    never deleted and no purge is designed yet (database phase 1 §9).
    """
    async with session_factory() as session:
        await ShareRepository(session).abandon_stale(updated_before=now() - older_than)
        await session.commit()
    purged = 0
    while True:
        async with session_factory() as session:
            shares = ShareRepository(session)
            jobs = await shares.unpurged_cancelled(limit=PURGE_BATCH)
            if not jobs:
                return purged
            for job_id in jobs:
                try:
                    targets = await shares.copy_targets(job_id=job_id)
                    for file in await FileService(session).by_ids(targets):
                        await storage.delete_object(
                            bucket=file.bucket, object_key=file.object_key
                        )
                except ObjectStorageError:
                    logger.warning(
                        "chat.copy_purge_failed",
                        extra={"fields": {"job_id": str(job_id)}},
                    )
                    return purged
                await shares.mark_purged(job_id=job_id)
                await session.commit()
                purged += 1
