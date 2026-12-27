"""Invitations into an organization (O02; QD-25)."""

from datetime import timedelta
from uuid import UUID

from sqlalchemy import RowMapping
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.clock import now
from app.common.errors import fail
from app.common.principal import Principal
from app.common.tokens import digest, new_token
from app.config.settings import get_settings
from app.infrastructure.email import Letter
from app.modules.auth.service import AuthService
from app.modules.authorization.service import AuthorizationService
from app.modules.organizations.invitation_repository import InvitationRepository
from app.modules.organizations.letters import invitation_letter
from app.modules.organizations.member_repository import MemberRepository
from app.modules.organizations.members import MEMBER_MANAGE
from app.modules.organizations.role_repository import RoleRepository
from app.modules.organizations.roles import MEMBER_ROLE
from app.modules.organizations.schemas import (
    InvitationCreate,
    InvitationListResponse,
    InvitationPreview,
    InvitationRegister,
    InvitationResponse,
    JoinedOrganization,
)
from app.modules.workspaces.schemas import WorkspaceContext
from app.modules.workspaces.service import WorkspaceService, organization_of


class InvitationService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._invitations = InvitationRepository(session)
        self._members = MemberRepository(session)
        self._roles = RoleRepository(session)
        self._authorization = AuthorizationService(session)

    async def list_invitations(
        self, workspace: WorkspaceContext
    ) -> InvitationListResponse:
        await self._authorization.require(workspace, *MEMBER_MANAGE)
        rows = await self._invitations.pending_invitations(
            organization_id=organization_of(workspace)
        )
        return InvitationListResponse(
            data=[InvitationResponse.model_validate(dict(row)) for row in rows]
        )

    async def invite(
        self, workspace: WorkspaceContext, user: Principal, data: InvitationCreate
    ) -> tuple[InvitationResponse, Letter]:
        """A new link for the email; one still pending is revoked by it."""
        await self._authorization.require(workspace, *MEMBER_MANAGE)
        org = organization_of(workspace)
        email = data.email
        await self._members.lock_organization(organization_id=org)
        if await self._members.has_active_email(organization_id=org, email=email):
            fail(409, "already_member")
        await self._invitations.expire_pending(organization_id=org)
        await self._invitations.revoke_pending(organization_id=org, email=email)
        raw = new_token()
        invitation_id = await self._invitations.add_invitation(
            organization_id=org,
            email=email,
            invited_by=user.id,
            token_hash=digest(raw),
            expires_at=now() + timedelta(days=get_settings().invitation_days),
        )
        (row,) = await self._invitations.pending_invitations(
            organization_id=org, invitation_id=invitation_id
        )
        invitation = await self._invitations.invitation_by_token(token_hash=digest(raw))
        assert invitation is not None
        # The last statement: a read after it would open a transaction that
        # stays open while the letter is sent.
        await self._session.commit()
        letter = invitation_letter(
            to=email,
            organization_name=invitation["organization_name"],
            inviter_name=user.name,
            token=raw,
        )
        return InvitationResponse.model_validate(dict(row)), letter

    async def revoke_invitation(
        self, workspace: WorkspaceContext, invitation_id: UUID
    ) -> None:
        await self._authorization.require(workspace, *MEMBER_MANAGE)
        if not await self._invitations.revoke_pending(
            organization_id=organization_of(workspace), invitation_id=invitation_id
        ):
            fail(404, "invitation_not_found")
        await self._session.commit()

    async def preview(self, token: str) -> InvitationPreview:
        invitation = await self._invitations.invitation_by_token(
            token_hash=digest(token)
        )
        if invitation is None or not invitation["organization_active"]:
            fail(404, "invitation_not_found")
        status = invitation["status"]
        if status == "pending" and invitation["expires_at"] <= now():
            status = "expired"
        return InvitationPreview(
            organization_name=invitation["organization_name"],
            email=invitation["email"],
            status=status,
            account_exists=await AuthService(self._session).account_exists(
                email=invitation["email"]
            ),
        )

    async def accept(self, *, user: Principal, token: str) -> JoinedOrganization:
        invitation = await self._open_invitation(token)
        # The link was sent to this address: only its account may use it.
        if invitation["email"].lower() != user.email.lower():
            fail(403, "invitation_email_mismatch")
        return await self._join(invitation, user.id)

    async def register(self, data: InvitationRegister) -> JoinedOrganization:
        """Open to anyone holding the link, also when sign-up is closed: the
        invitation is what authorizes the account (QD-25)."""
        password_hash = await AuthService.hash_password(data.password)
        invitation = await self._open_invitation(data.token)
        user_id = await AuthService(self._session).create_account(
            name=data.name,
            email=invitation["email"],
            password_hash=password_hash,
            email_verified=True,
        )
        return await self._join(invitation, user_id)

    async def _open_invitation(self, token: str) -> RowMapping:
        """The invitation, locked. The organization comes first, as in
        `invite`: the other way round the two could wait for each other."""
        found = await self._invitations.invitation_by_token(token_hash=digest(token))
        if found is None:
            fail(404, "invitation_not_found")
        await self._members.lock_organization(organization_id=found["organization_id"])
        invitation = await self._invitations.invitation_by_token(
            token_hash=digest(token), lock=True
        )
        if invitation is None or not invitation["organization_active"]:
            fail(404, "invitation_not_found")
        if invitation["status"] == "pending" and invitation["expires_at"] <= now():
            await self._invitations.mark_invitation(
                invitation_id=invitation["id"], status="expired"
            )
            await self._session.commit()
            fail(410, "invitation_expired")
        if invitation["status"] != "pending":
            fail(410, f"invitation_{invitation['status']}")
        return invitation

    async def _join(self, invitation: RowMapping, user_id: UUID) -> JoinedOrganization:
        """Create or reactivate the membership as a plain member, verify the
        email (the link reached it) and consume the invitation, atomically."""
        org = invitation["organization_id"]
        member = await self._members.by_user(organization_id=org, user_id=user_id)
        if member is None or not member["is_active"]:
            if member is None:
                member_id = await self._members.add(
                    organization_id=org, user_id=user_id
                )
            else:
                member_id = member["id"]
                await self._members.reactivate(organization_id=org, member_id=member_id)
            role_id = await self._roles.role_by_key(
                organization_id=org, role_key=MEMBER_ROLE
            )
            await self._roles.set_roles(
                organization_id=org, member_id=member_id, role_ids={role_id}
            )
        await AuthService(self._session).mark_email_verified(user_id=user_id)
        await self._invitations.mark_invitation(
            invitation_id=invitation["id"], status="accepted", accepted_by=user_id
        )
        await self._session.commit()
        workspace = await WorkspaceService(self._session).organization_context(
            user_id=user_id, organization_id=org
        )
        return JoinedOrganization(organization_id=org, workspace_id=workspace.id)
