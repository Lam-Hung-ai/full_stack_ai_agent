"""Roles of an organization: what each grants and who holds it (QD-24)."""

from uuid import UUID

from sqlalchemy import RowMapping
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.errors import fail
from app.modules.authorization.catalog import PERMISSIONS
from app.modules.authorization.service import AuthorizationService
from app.modules.organizations.member_repository import MemberRepository
from app.modules.organizations.role_repository import OWNER_ROLE, RoleRepository
from app.modules.organizations.schemas import (
    RoleCreate,
    RoleListResponse,
    RoleResponse,
    RoleUpdate,
)
from app.modules.workspaces.schemas import WorkspaceContext
from app.modules.workspaces.service import organization_of

MEMBER_ROLE = "member"
ROLE_MANAGE = ("role", "manage")


class RoleService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._roles = RoleRepository(session)
        self._members = MemberRepository(session)
        self._authorization = AuthorizationService(session)

    async def is_owner(self, workspace: WorkspaceContext) -> bool:
        if workspace.member_id is None:
            return False
        return OWNER_ROLE in await self._roles.member_role_keys(
            member_id=workspace.member_id
        )

    async def list_roles(self, workspace: WorkspaceContext) -> RoleListResponse:
        await self._authorization.require(workspace, *ROLE_MANAGE)
        rows = await self._roles.roles(organization_id=organization_of(workspace))
        return RoleListResponse(data=[_role(row) for row in rows])

    async def create_role(
        self, workspace: WorkspaceContext, data: RoleCreate
    ) -> RoleResponse:
        await self._authorization.require(workspace, *ROLE_MANAGE)
        org = organization_of(workspace)
        await self._members.lock_organization(organization_id=org)
        keys = set(data.permissions)
        await self.check_grants(workspace, keys)
        await self._ensure_free_name(org, data.name)
        try:
            role_id = await self._roles.create_role(
                organization_id=org, name=data.name, description=data.description
            )
            await self._roles.set_role_permissions(role_id=role_id, keys=keys)
            await self._session.commit()
        except IntegrityError:
            await self._session.rollback()
            fail(409, "role_name_taken")
        return await self._get_role(org, role_id)

    async def update_role(
        self, workspace: WorkspaceContext, role_id: UUID, data: RoleUpdate
    ) -> RoleResponse:
        await self._authorization.require(workspace, *ROLE_MANAGE)
        org = organization_of(workspace)
        await self._members.lock_organization(organization_id=org)
        role = await self._get_role(org, role_id)
        if role.locked or (role.role_key and "name" in data.model_fields_set):
            fail(409, "role_locked")
        values = data.model_dump(include={"name", "description"}, exclude_unset=True)
        if "name" in values:
            if values["name"] is None:
                fail(422, "invalid_role_name")
            await self._ensure_free_name(org, values["name"], except_id=role_id)
        if data.permissions is not None:
            keys = set(data.permissions)
            # Only what is added must be held: removing a grant escalates nothing.
            await self.check_grants(workspace, keys - set(role.permissions))
        try:
            if values:
                await self._roles.update_role(
                    organization_id=org, role_id=role_id, values=values
                )
            if data.permissions is not None:
                await self._roles.set_role_permissions(
                    role_id=role_id, keys=set(data.permissions)
                )
            await self._session.commit()
        except IntegrityError:
            await self._session.rollback()
            fail(409, "role_name_taken")
        return await self._get_role(org, role_id)

    async def delete_role(self, workspace: WorkspaceContext, role_id: UUID) -> None:
        await self._authorization.require(workspace, *ROLE_MANAGE)
        org = organization_of(workspace)
        await self._members.lock_organization(organization_id=org)
        role = await self._get_role(org, role_id)
        if role.role_key:
            fail(409, "role_locked")
        await self._roles.delete_role(organization_id=org, role_id=role_id)
        await self._session.commit()

    async def _get_role(self, organization_id: UUID, role_id: UUID) -> RoleResponse:
        rows = await self._roles.roles(organization_id=organization_id, role_id=role_id)
        if not rows:
            fail(404, "role_not_found")
        return _role(rows[0])

    async def require_owner(self, workspace: WorkspaceContext) -> None:
        if not await self.is_owner(workspace):
            fail(403, "owner_required")

    async def check_grants(self, workspace: WorkspaceContext, keys: set[str]) -> None:
        """Known permissions only, and none the actor lacks unless an owner."""
        known = {f"{item.resource}.{item.action}" for item in PERMISSIONS}
        if unknown := keys - known:
            fail(422, "unknown_permission", details={"permissions": sorted(unknown)})
        if await self.is_owner(workspace):
            return
        if missing := keys - await self._authorization.permissions_of(workspace):
            fail(403, "permission_escalation", details={"permissions": sorted(missing)})

    async def _ensure_free_name(
        self, organization_id: UUID, name: str, except_id: UUID | None = None
    ) -> None:
        if await self._roles.name_taken(
            organization_id=organization_id, name=name, except_id=except_id
        ):
            fail(409, "role_name_taken")

    async def permissions_of_roles(
        self, organization_id: UUID, role_ids: set[UUID]
    ) -> set[str]:
        if not role_ids:
            return set()
        rows = await self._roles.roles(organization_id=organization_id)
        return {
            key for row in rows if row["id"] in role_ids for key in row["permissions"]
        }

    async def sync_catalog(self) -> None:
        """Make the permissions table match the code catalog, and give owner
        roles whatever is new (QD-24). Run by `uv run iam sync-permissions`."""
        await self._authorization.sync_permissions()
        await self._roles.grant_all_to_owner_roles()
        await self._session.commit()


def _role(row: RowMapping) -> RoleResponse:
    return RoleResponse.model_validate(
        {
            **row,
            "permissions": list(row["permissions"]),
            "locked": row["role_key"] == OWNER_ROLE,
        }
    )
