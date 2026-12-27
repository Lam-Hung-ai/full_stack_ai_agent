"""Share a chat as a sealed snapshot of its whole tree (O03; database phase 1
§7–8, phase 2 §8; QD-28).

A personal chat is shared by public link, an organization chat only with
active members of that organization. Readers get the snapshot, never the
live conversation; publishing again makes a new version behind the same link.
"""

from datetime import datetime
from uuid import UUID, uuid7

from sqlalchemy import RowMapping
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.errors import fail
from app.common.principal import Principal
from app.common.tokens import digest
from app.infrastructure.storage.client import ObjectStorage
from app.modules.authorization.service import AuthorizationService
from app.modules.conversations.service import ConversationService
from app.modules.conversations.transcripts import TranscriptService, remap_bundle
from app.modules.conversations.tree import TurnTree
from app.modules.files.schemas import DownloadResponse
from app.modules.files.service import FileService
from app.modules.shares.links import link_token_hash, share_url
from app.modules.shares.repository import ShareRepository
from app.modules.shares.schemas import (
    SharedConversation,
    SharedTurn,
    ShareResponse,
)

SHARE_PERMISSION = ("conversation", "share")
TERMINAL = frozenset({"completed", "failed", "cancelled"})


class ShareService:
    def __init__(
        self, session: AsyncSession, storage: ObjectStorage | None = None
    ) -> None:
        self._session = session
        self._storage = storage
        self._shares = ShareRepository(session)

    async def get(self, *, user: Principal, conversation_id: UUID) -> ShareResponse:
        await ConversationService(self._session).require_owned(
            user=user, conversation_id=conversation_id
        )
        share = await self._shares.live_share(
            conversation_id=conversation_id, created_by=user.id
        )
        published = (
            await self._shares.published(share_id=share["id"]) if share else None
        )
        if share is None or published is None:
            fail(404, "share_not_found")
        return _response(share, published["version"], published["sealed_at"])

    async def publish(self, *, user: Principal, conversation_id: UUID) -> ShareResponse:
        """Create the share if needed and publish the chat as it is now."""
        conversation, workspace = await ConversationService(self._session).owned(
            user=user, conversation_id=conversation_id, lock=True
        )
        await AuthorizationService(self._session).require(workspace, *SHARE_PERMISSION)
        tree = await TranscriptService(self._session).turns(
            conversation_id=conversation_id
        )
        if not tree:
            fail(409, "nothing_to_share")
        if any(row["status"] not in TERMINAL for row in tree):
            # The snapshot needs a consistent baseline (phase 1 §8.9).
            fail(409, "conversation_busy")
        share = await self._shares.live_share(
            conversation_id=conversation_id, created_by=user.id
        )
        try:
            if share is None:
                share_id = UUID(str(uuid7()))
                await self._shares.add_share(
                    id=share_id,
                    source_conversation_id=conversation_id,
                    workspace_id=workspace.id,
                    created_by=user.id,
                    mode="public" if workspace.kind == "personal" else "organization",
                    organization_id=workspace.organization_id,
                    link_token_hash=link_token_hash(share_id),
                )
                share = await self._shares.live_share(
                    conversation_id=conversation_id, created_by=user.id
                )
                assert share is not None
            snapshot = await self._shares.add_snapshot(
                share_id=share["id"],
                workspace_id=workspace.id,
                title=conversation["title"],
            )
            current = await self._fill(snapshot["id"], workspace.id, conversation, tree)
            sealed_at = await self._shares.seal(
                snapshot_id=snapshot["id"], current_turn_id=current
            )
            await self._shares.publish(share_id=share["id"], snapshot_id=snapshot["id"])
            await self._session.commit()
        except DBAPIError:
            # A turn started between the check and the snapshot triggers.
            await self._session.rollback()
            fail(409, "conversation_busy")
        return _response(share, snapshot["version"], sealed_at)

    async def revoke(self, *, user: Principal, conversation_id: UUID) -> None:
        await ConversationService(self._session).require_owned(
            user=user, conversation_id=conversation_id
        )
        share = await self._shares.live_share(
            conversation_id=conversation_id, created_by=user.id
        )
        if share is None:
            fail(404, "share_not_found")
        await self._shares.revoke(share_id=share["id"])
        await self._session.commit()

    async def view(self, *, user: Principal | None, token: str) -> SharedConversation:
        share = await self.readable(user=user, token=token)
        rows = await self._shares.snapshot_turns(
            snapshot_id=share["current_snapshot_id"]
        )
        tree = TurnTree((row["id"], row["parent_turn_id"]) for row in rows)
        return SharedConversation(
            title=share["title"],
            mode=share["mode"],
            version=share["version"],
            published_at=share["sealed_at"],
            current_turn_id=share["current_turn_id"],
            turns=[
                SharedTurn(
                    id=row["id"],
                    parent_turn_id=row["parent_turn_id"],
                    role=row["role"],
                    status=row["status"],
                    content=row["content"],
                    created_at=row["original_created_at"],
                    sibling_ids=tree.siblings(row["id"]),
                )
                for row in rows
            ],
            can_copy=user is not None,
        )

    async def file_link(
        self, *, user: Principal | None, token: str, file_id: UUID
    ) -> DownloadResponse:
        share = await self.readable(user=user, token=token)
        if not await self._shares.can_read_file(
            user_id=user.id if user else None, share_id=share["id"], file_id=file_id
        ):
            fail(404, "file_not_found")
        files = FileService(self._session, self._storage)
        (row,) = await files.by_ids([file_id])
        return files.download_link(row)

    async def readable(self, *, user: Principal | None, token: str) -> RowMapping:
        """The share behind a link, if this reader may read it now; one 404
        for every other case so a link reveals nothing."""
        share = await self._shares.by_token_hash(digest(token))
        if share is None or not await self._shares.can_read(
            user_id=user.id if user else None, share_id=share["id"]
        ):
            fail(404, "share_not_found")
        return share

    async def _fill(
        self,
        snapshot_id: UUID,
        workspace_id: UUID,
        conversation: RowMapping,
        tree: list[RowMapping],
    ) -> UUID:
        """Copy the transcript into the snapshot under new ids; returns the
        snapshot id of the branch the owner had open."""
        new_id = {row["id"]: UUID(str(uuid7())) for row in tree}
        await self._shares.add_turns(
            [
                {
                    "snapshot_id": snapshot_id,
                    "id": new_id[row["id"]],
                    "parent_turn_id": new_id.get(row["parent_turn_id"]),
                    "role": row["role"],
                    "status": row["status"],
                    "content": remap_bundle(row, new_id[row["id"]], {}),
                    "attachments": row["attachments"],
                    "original_created_at": row["created_at"],
                }
                for row in tree
            ]
        )
        links = await TranscriptService(self._session).attachments(
            conversation_id=conversation["id"]
        )
        await self._shares.add_files(
            snapshot_id=snapshot_id,
            workspace_id=workspace_id,
            file_ids=list(dict.fromkeys(link["id"] for link in links)),
        )
        await self._shares.add_turn_files(
            snapshot_id=snapshot_id,
            links=[(new_id[link["turn_id"]], link["id"]) for link in links],
        )
        current = conversation["current_turn_id"] or TurnTree(
            (row["id"], row["parent_turn_id"]) for row in tree
        ).latest_leaf(tree[0]["id"])
        return new_id[current]


def _response(share: RowMapping, version: int, published_at: datetime) -> ShareResponse:
    return ShareResponse(
        id=share["id"],
        mode=share["mode"],
        url=share_url(share["id"]),
        version=version,
        published_at=published_at,
    )
