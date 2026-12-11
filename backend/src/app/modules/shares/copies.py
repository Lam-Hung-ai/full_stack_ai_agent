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

from app.common.exceptions.handlers import fail
from app.common.principal import Principal
from app.common.storage.client import ObjectStorage
from app.common.storage.exceptions import ObjectStorageError
from app.config.security import now
from app.database.session import SessionFactory
from app.modules.authorization.service import AuthorizationService
from app.modules.conversations.schemas import CopiedTurn
from app.modules.conversations.service import ConversationService
from app.modules.files.schemas import CopySource
from app.modules.files.service import FileService
from app.modules.shares.repository import ShareRepository
from app.modules.shares.schemas import CopyRequest, CopyResponse
from app.modules.shares.service import ShareService, remap_bundle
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
        workspace_id = await self._target_workspace(user, share)
        workspace = await WorkspaceService(self._session).context(
            user_id=user.id, workspace_id=workspace_id
        )
        await AuthorizationService(self._session).require(
            workspace, "conversation", "create"
        )
        snapshot_id = share["current_snapshot_id"]
        conversations = ConversationService(self._session)
        target = await conversations.create_copy_target(
            workspace_id, user.id, share["title"]
        )
        # The job comes before any payload (guard_copy_scope).
        job = await self._shares.add_job(
            requested_by=user.id,
            snapshot_id=snapshot_id,
            target_workspace_id=workspace_id,
            target_conversation_id=target["id"],
            client_request_id=client_request_id,
        )
        files = FileService(self._session)
        links = await self._shares.snapshot_file_links(snapshot_id=snapshot_id)
        new_file: dict[str, str] = {}
        for link in links:
            if str(link["id"]) in new_file:
                continue
            target_file = await files.add_copy_of(
                CopySource(
                    bucket=link["bucket"],
                    original_name=link["original_name"],
                    content_type=link["content_type"],
                    size_bytes=link["size_bytes"],
                    checksum_sha256=link["checksum_sha256"],
                ),
                workspace_id,
                user.id,
            )
            new_file[str(link["id"])] = str(target_file)
        await self._shares.add_copy_files(
            job_id=job["id"],
            pairs=[(UUID(old), UUID(new)) for old, new in new_file.items()],
        )
        turns, current = await self._copied_turns(
            snapshot_id, share["current_turn_id"], new_file, links
        )
        await conversations.write_copied_tree(target["id"], user.id, turns, current)
        await self._session.commit()
        return job

    async def _copied_turns(
        self,
        snapshot_id: UUID,
        current_turn_id: UUID,
        new_file: dict[str, str],
        links: list[RowMapping],
    ) -> tuple[list[CopiedTurn], UUID]:
        """The snapshot's turns under new ids (parents before children) and
        the new id of the current one."""
        rows = await self._shares.snapshot_turns(snapshot_id=snapshot_id)
        new_id = {row["id"]: UUID(str(uuid7())) for row in rows}
        files_of: dict[UUID, list[UUID]] = {}
        for link in links:
            files_of.setdefault(link["turn_id"], []).append(
                UUID(new_file[str(link["id"])])
            )
        turns = [
            CopiedTurn(
                id=new_id[row["id"]],
                parent_id=new_id.get(row["parent_turn_id"]),
                role=row["role"],
                status=row["status"],
                content=remap_bundle(row, new_id[row["id"]], new_file),
                file_ids=files_of.get(row["id"], []),
            )
            for row in rows
        ]
        return turns, new_id[current_turn_id]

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
        # No transaction stays open across storage calls (AGENTS §19).
        await self._session.commit()
        try:
            for item in pending:
                await self._storage.copy_object(
                    source_bucket=item["source_bucket"],
                    source_key=item["source_key"],
                    destination_bucket=item["target_bucket"],
                    destination_key=item["target_key"],
                )
                if not await self._shares.mark_copied(
                    job_id=job["id"],
                    lease_token=lease,
                    target_file_id=item["target_stored_file_id"],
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

    async def _target_workspace(self, user: Principal, share: RowMapping) -> UUID:
        """Public → the reader's personal workspace; organization → that
        organization's workspace (never across the two, phase 1 §7)."""
        workspaces = WorkspaceService(self._session)
        if share["mode"] == "public":
            personal = await workspaces.personal_workspace_id(user.id)
            if personal is None:
                fail(404, "share_not_found")
            return personal
        workspace_id = await workspaces.organization_workspace_id(
            user.id, share["organization_id"]
        )
        if workspace_id is None:
            fail(404, "share_not_found")
        return workspace_id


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
                    for target in await shares.copy_targets(job_id=job_id):
                        await storage.delete_object(
                            bucket=target["bucket"], object_key=target["object_key"]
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
