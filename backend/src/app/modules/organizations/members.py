"""Memberships and the roles members hold (O02, O07; QD-24).

Owner/admin manage members inside their organization only. Two guards keep
that from becoming a way up: only an owner gives or takes the owner role or
removes an owner, and nobody hands out a role granting what they lack. The
organization always keeps an active owner (also enforced by a deferred
trigger, checked here first for a clear error).
"""

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.common.errors import fail
from app.common.pagination import PageParams, Pagination
from app.common.principal import Principal
from app.modules.authorization.service import AuthorizationService
from app.modules.conversations.turns import TurnService
from app.modules.organizations.member_repository import MemberRepository
from app.modules.organizations.role_repository import OWNER_ROLE, RoleRepository
from app.modules.organizations.roles import ROLE_MANAGE, RoleService
from app.modules.organizations.schemas import (
    MemberListResponse,
    MemberResponse,
    MemberUpdate,
)
from app.modules.workspaces.schemas import WorkspaceContext
from app.modules.workspaces.service import organization_of

MEMBER_MANAGE = ("member", "manage")


class MemberService:
    def __init__(
        self, session: AsyncSession, *, turns: TurnService | None = None
    ) -> None:
        """`turns` stops the work a departing member left running; needed only by
        `remove` and `leave`."""
        self._session = session
        self._members = MemberRepository(session)
        self._roles = RoleRepository(session)
        self._role_service = RoleService(session)
        self._authorization = AuthorizationService(session)
        self._turns = turns

    async def list(
        self, workspace: WorkspaceContext, params: PageParams
    ) -> MemberListResponse:
        await self._authorization.require(workspace, *MEMBER_MANAGE)
        rows, total = await self._members.listing(
            organization_id=organization_of(workspace),
            limit=params.page_size,
            offset=params.offset,
        )
        return MemberListResponse(
            data=[MemberResponse.model_validate(dict(row)) for row in rows],
            pagination=Pagination.of(params, total),
        )

    async def update_roles(
        self, workspace: WorkspaceContext, member_id: UUID, data: MemberUpdate
    ) -> MemberResponse:
        await self._authorization.require(workspace, *ROLE_MANAGE)
        org = organization_of(workspace)
        await self._members.lock_organization(organization_id=org)
        await self._require_member(org, member_id)
        wanted = set(data.role_ids)
        found = await self._roles.active_roles(organization_id=org, role_ids=wanted)
        if len(found) != len(wanted):
            fail(422, "unknown_role")
        held = await self._roles.held_roles(organization_id=org, member_id=member_id)
        changed = {row["id"] for row in held} ^ wanted
        owner_rows = [row for row in [*found, *held] if row["role_key"] == OWNER_ROLE]
        if any(row["id"] in changed for row in owner_rows):
            await self._role_service.require_owner(workspace)
            if not any(row["role_key"] == OWNER_ROLE for row in found):
                await self._keep_an_owner(org, leaving=member_id)
        added = wanted - {row["id"] for row in held}
        await self._role_service.check_grants(
            workspace, await self._role_service.permissions_of_roles(org, added)
        )
        await self._roles.set_roles(
            organization_id=org, member_id=member_id, role_ids=wanted
        )
        await self._session.commit()
        return await self._view(org, member_id)

    async def remove(self, workspace: WorkspaceContext, member_id: UUID) -> None:
        await self._authorization.require(workspace, *MEMBER_MANAGE)
        org = organization_of(workspace)
        await self._members.lock_organization(organization_id=org)
        target = await self._require_member(org, member_id)
        if member_id in await self._members.active_owners(organization_id=org):
            await self._role_service.require_owner(workspace)
            await self._keep_an_owner(org, leaving=member_id)
        await self._depart(workspace, org, member_id, target["user_id"])

    async def leave(self, workspace: WorkspaceContext, user: Principal) -> None:
        org = organization_of(workspace)
        await self._members.lock_organization(organization_id=org)
        member = await self._members.by_user(organization_id=org, user_id=user.id)
        if member is None or not member["is_active"]:
            fail(404, "organization_not_found")
        await self._keep_an_owner(org, leaving=member["id"])
        await self._depart(workspace, org, member["id"], user.id)

    async def _depart(
        self, workspace: WorkspaceContext, org: UUID, member_id: UUID, user_id: UUID
    ) -> None:
        await self._roles.set_roles(
            organization_id=org, member_id=member_id, role_ids=set()
        )
        await self._members.deactivate(organization_id=org, member_id=member_id)
        await self._session.commit()
        if self._turns is not None:
            await self._turns.stop_departed(workspace_id=workspace.id, user_id=user_id)

    async def _require_member(self, org: UUID, member_id: UUID):
        member = await self._members.get(organization_id=org, member_id=member_id)
        if member is None:
            fail(404, "member_not_found")
        return member

    async def _keep_an_owner(self, org: UUID, *, leaving: UUID) -> None:
        if not await self._members.active_owners(organization_id=org) - {leaving}:
            fail(409, "last_owner")

    async def _view(self, org: UUID, member_id: UUID) -> MemberResponse:
        rows, _ = await self._members.listing(
            organization_id=org, limit=1, offset=0, member_id=member_id
        )
        return MemberResponse.model_validate(dict(rows[0]))
