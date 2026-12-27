from sqlalchemy.ext.asyncio import AsyncSession

from app.common.errors import fail
from app.modules.authorization.catalog import PERMISSIONS, PERSONAL_ALLOWED
from app.modules.authorization.repository import AuthorizationRepository
from app.modules.authorization.schemas import (
    PermissionListResponse,
    PermissionResponse,
)
from app.modules.workspaces.schemas import WorkspaceContext


class AuthorizationService:
    def __init__(
        self, session: AsyncSession, repository: AuthorizationRepository | None = None
    ) -> None:
        self._authorization = repository or AuthorizationRepository(session)

    async def can(
        self, workspace: WorkspaceContext, resource: str, action: str
    ) -> bool:
        if workspace.kind == "personal":
            return (resource, action) in PERSONAL_ALLOWED
        if workspace.member_id is None:
            return False
        return await self._authorization.member_has(
            member_id=workspace.member_id, resource=resource, action=action
        )

    async def require(
        self, workspace: WorkspaceContext, resource: str, action: str
    ) -> None:
        if not await self.can(workspace, resource, action):
            fail(
                403, "permission_denied", details={"permission": f"{resource}.{action}"}
            )

    async def permissions_of(self, workspace: WorkspaceContext) -> set[str]:
        """Every `resource.action` the workspace context may perform."""
        if workspace.kind == "personal":
            return {f"{resource}.{action}" for resource, action in PERSONAL_ALLOWED}
        if workspace.member_id is None:
            return set()
        return await self._authorization.member_permissions(
            member_id=workspace.member_id
        )

    async def catalog(self) -> PermissionListResponse:
        rows = await self._authorization.catalog()
        return PermissionListResponse(
            data=[
                PermissionResponse.model_validate(
                    {**row, "key": f"{row['resource']}.{row['action']}"}
                )
                for row in rows
            ]
        )

    async def sync_permissions(self) -> None:
        """Make the permissions table match the code catalog. Joins the caller's
        transaction (`RoleService.sync_catalog` then grants owners the new ones)."""
        await self._authorization.upsert_permissions(PERMISSIONS)
