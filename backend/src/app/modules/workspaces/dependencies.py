from typing import Annotated
from uuid import UUID

from fastapi import Depends

from app.infrastructure.database.session import SessionDep
from app.infrastructure.http.authentication import CurrentUser
from app.modules.workspaces.schemas import WorkspaceContext
from app.modules.workspaces.service import WorkspaceService


async def current_workspace(
    workspace_id: UUID, user: CurrentUser, session: SessionDep
) -> WorkspaceContext:
    """Resolve `{workspace_id}` from the path for the current user (QD-10).

    Membership is re-checked on every request; a removed member loses access
    immediately even with a valid access token.
    """
    return await WorkspaceService(session).context(
        user_id=user.id, workspace_id=workspace_id
    )


CurrentWorkspace = Annotated[WorkspaceContext, Depends(current_workspace)]


async def current_organization(
    organization_id: UUID, user: CurrentUser, session: SessionDep
) -> WorkspaceContext:
    """Resolve `{organization_id}` from the path to the organization's workspace
    context. Active membership is re-checked on every request; 404 otherwise."""
    return await WorkspaceService(session).organization_context(
        user_id=user.id, organization_id=organization_id
    )


CurrentOrganization = Annotated[WorkspaceContext, Depends(current_organization)]
