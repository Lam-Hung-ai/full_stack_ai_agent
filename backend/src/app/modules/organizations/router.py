from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.pagination import PageParams, page_params
from app.common.schemas import TokenInput
from app.config.settings import get_settings
from app.infrastructure.database.session import SessionDep, open_session
from app.infrastructure.email import MailerDep, deliver
from app.infrastructure.http.authentication import CurrentUser
from app.infrastructure.http.rate_limit import rate_limit, user_rate_limit
from app.modules.ai.dependencies import RunnerDep
from app.modules.ai.runtime.runner import Runner
from app.modules.conversations.turns import TurnService
from app.modules.organizations.invitations import InvitationService
from app.modules.organizations.members import MemberService
from app.modules.organizations.roles import RoleService
from app.modules.organizations.schemas import (
    InvitationCreate,
    InvitationListResponse,
    InvitationPreview,
    InvitationRegister,
    InvitationResponse,
    JoinedOrganization,
    MemberListResponse,
    MemberResponse,
    MemberUpdate,
    OrganizationCreate,
    OrganizationResponse,
    OrganizationUpdate,
    RoleCreate,
    RoleListResponse,
    RoleResponse,
    RoleUpdate,
)
from app.modules.organizations.service import OrganizationService
from app.modules.workspaces.dependencies import CurrentOrganization

INVITATIONS_PER_HOUR = 50

router = APIRouter(prefix="/organizations", tags=["Organizations"])
members_router = APIRouter(prefix="/organizations/{organization_id}", tags=["Members"])
#: Token endpoints: whoever holds an invitation link, signed in or not.
invitations_router = APIRouter(
    prefix="/invitations",
    tags=["Members"],
    # As strict as signing in: one of these creates an account.
    dependencies=[
        Depends(rate_limit("invitations", lambda: get_settings().auth_rate_limit))
    ],
)
roles_router = APIRouter(prefix="/organizations/{organization_id}", tags=["Roles"])


def _turns(session: AsyncSession, runner: Runner) -> TurnService:
    return TurnService(session, runner=runner, session_factory=open_session)


@router.post(
    "", status_code=status.HTTP_201_CREATED, response_model=OrganizationResponse
)
async def create_organization(
    data: OrganizationCreate, user: CurrentUser, session: SessionDep
) -> OrganizationResponse:
    """The creator becomes its owner; the organization gets its workspace."""
    return await OrganizationService(session).create(user=user, data=data)


@router.get("/{organization_id}", response_model=OrganizationResponse)
async def get_organization(
    organization: CurrentOrganization, session: SessionDep
) -> OrganizationResponse:
    return await OrganizationService(session).get(organization)


@router.patch("/{organization_id}", response_model=OrganizationResponse)
async def update_organization(
    data: OrganizationUpdate, organization: CurrentOrganization, session: SessionDep
) -> OrganizationResponse:
    return await OrganizationService(session).update(organization, data)


@members_router.get("/members", response_model=MemberListResponse)
async def list_members(
    organization: CurrentOrganization,
    session: SessionDep,
    params: Annotated[PageParams, Depends(page_params)],
) -> MemberListResponse:
    return await MemberService(session).list(organization, params)


@members_router.patch("/members/{member_id}", response_model=MemberResponse)
async def update_member(
    member_id: UUID,
    data: MemberUpdate,
    organization: CurrentOrganization,
    session: SessionDep,
) -> MemberResponse:
    return await MemberService(session).update_roles(organization, member_id, data)


@members_router.delete("/members/{member_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_member(
    member_id: UUID,
    organization: CurrentOrganization,
    session: SessionDep,
    runner: RunnerDep,
) -> None:
    """End the membership; the member's unfinished turns here are stopped."""
    turns = _turns(session, runner)
    await MemberService(session).remove(organization, member_id, turns=turns)


@members_router.post("/leave", status_code=status.HTTP_204_NO_CONTENT)
async def leave_organization(
    organization: CurrentOrganization,
    user: CurrentUser,
    session: SessionDep,
    runner: RunnerDep,
) -> None:
    turns = _turns(session, runner)
    await MemberService(session).leave(organization, user, turns=turns)


@members_router.get("/invitations", response_model=InvitationListResponse)
async def list_invitations(
    organization: CurrentOrganization, session: SessionDep
) -> InvitationListResponse:
    return await InvitationService(session).list_invitations(organization)


@members_router.post(
    "/invitations",
    status_code=status.HTTP_201_CREATED,
    response_model=InvitationResponse,
    # Each invitation is a letter from our address: bounded per sender.
    dependencies=[
        Depends(
            user_rate_limit("invitation-letters", INVITATIONS_PER_HOUR, window=3600)
        )
    ],
)
async def invite(
    data: InvitationCreate,
    organization: CurrentOrganization,
    user: CurrentUser,
    session: SessionDep,
    mailer: MailerDep,
    background: BackgroundTasks,
) -> InvitationResponse:
    """Sending again to the same email replaces the pending link."""
    invitation, letter = await InvitationService(session).invite(
        organization, user, data
    )
    background.add_task(deliver, mailer, letter)
    return invitation


@members_router.delete(
    "/invitations/{invitation_id}", status_code=status.HTTP_204_NO_CONTENT
)
async def revoke_invitation(
    invitation_id: UUID, organization: CurrentOrganization, session: SessionDep
) -> None:
    await InvitationService(session).revoke_invitation(organization, invitation_id)


# The token travels in the body, never in a URL that proxies may log.


@invitations_router.post("/preview", response_model=InvitationPreview)
async def preview_invitation(
    data: TokenInput, session: SessionDep
) -> InvitationPreview:
    return await InvitationService(session).preview(data.token)


@invitations_router.post("/accept", response_model=JoinedOrganization)
async def accept_invitation(
    data: TokenInput, user: CurrentUser, session: SessionDep
) -> JoinedOrganization:
    return await InvitationService(session).accept(user=user, token=data.token)


@invitations_router.post(
    "/register",
    status_code=status.HTTP_201_CREATED,
    response_model=JoinedOrganization,
)
async def register_with_invitation(
    data: InvitationRegister, session: SessionDep
) -> JoinedOrganization:
    return await InvitationService(session).register(data)


@roles_router.get("/roles", response_model=RoleListResponse)
async def list_roles(
    organization: CurrentOrganization, session: SessionDep
) -> RoleListResponse:
    return await RoleService(session).list_roles(organization)


@roles_router.post(
    "/roles",
    status_code=status.HTTP_201_CREATED,
    response_model=RoleResponse,
)
async def create_role(
    data: RoleCreate, organization: CurrentOrganization, session: SessionDep
) -> RoleResponse:
    return await RoleService(session).create_role(organization, data)


@roles_router.patch("/roles/{role_id}", response_model=RoleResponse)
async def update_role(
    role_id: UUID,
    data: RoleUpdate,
    organization: CurrentOrganization,
    session: SessionDep,
) -> RoleResponse:
    return await RoleService(session).update_role(organization, role_id, data)


@roles_router.delete(
    "/roles/{role_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_role(
    role_id: UUID, organization: CurrentOrganization, session: SessionDep
) -> None:
    await RoleService(session).delete_role(organization, role_id)
