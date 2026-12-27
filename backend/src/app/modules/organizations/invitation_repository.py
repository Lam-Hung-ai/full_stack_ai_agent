"""Invitations of an organization, by email and single-use token."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import RowMapping, insert, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.clock import now
from app.infrastructure.database.generated_tables import (
    t_organization_invitations as invitations,
)
from app.infrastructure.database.generated_tables import (
    t_organizations as organizations,
)
from app.infrastructure.database.generated_tables import t_users as users


class InvitationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def expire_pending(self, *, organization_id: UUID) -> None:
        """Pending rows past their expiry become expired (schema comment: do
        it before reinviting, the pending index allows one per email)."""
        await self._session.execute(
            update(invitations)
            .where(
                invitations.c.organization_id == organization_id,
                invitations.c.status == "pending",
                invitations.c.expires_at <= now(),
            )
            .values(status="expired")
        )

    async def revoke_pending(
        self,
        *,
        organization_id: UUID,
        email: str | None = None,
        invitation_id: UUID | None = None,
    ) -> bool:
        statement = update(invitations).where(
            invitations.c.organization_id == organization_id,
            invitations.c.status == "pending",
        )
        if email is not None:
            statement = statement.where(invitations.c.email == email)
        if invitation_id is not None:
            statement = statement.where(invitations.c.id == invitation_id)
        result = await self._session.execute(
            statement.values(status="revoked").returning(invitations.c.id)
        )
        return result.first() is not None

    async def add_invitation(
        self,
        *,
        organization_id: UUID,
        email: str,
        invited_by: UUID,
        token_hash: str,
        expires_at: datetime,
    ) -> UUID:
        statement = (
            insert(invitations)
            .values(
                organization_id=organization_id,
                email=email,
                invited_by=invited_by,
                token_hash=token_hash,
                expires_at=expires_at,
            )
            .returning(invitations.c.id)
        )
        return (await self._session.execute(statement)).scalar_one()

    async def pending_invitations(
        self, *, organization_id: UUID, invitation_id: UUID | None = None
    ) -> list[RowMapping]:
        statement = (
            select(
                invitations.c.id,
                invitations.c.email,
                invitations.c.status,
                invitations.c.expires_at,
                invitations.c.created_at,
                users.c.name.label("invited_by_name"),
            )
            .join(users, users.c.id == invitations.c.invited_by)
            .where(
                invitations.c.organization_id == organization_id,
                invitations.c.status == "pending",
                invitations.c.expires_at > now(),
            )
            .order_by(invitations.c.created_at.desc())
        )
        if invitation_id is not None:
            statement = statement.where(invitations.c.id == invitation_id)
        return list((await self._session.execute(statement)).mappings())

    async def invitation_by_token(
        self, *, token_hash: str, lock: bool = False
    ) -> RowMapping | None:
        statement = (
            select(
                invitations,
                organizations.c.name.label("organization_name"),
                organizations.c.is_active.label("organization_active"),
            )
            .join(organizations, organizations.c.id == invitations.c.organization_id)
            .where(invitations.c.token_hash == token_hash)
        )
        if lock:
            statement = statement.with_for_update(of=invitations)
        return (await self._session.execute(statement)).mappings().one_or_none()

    async def mark_invitation(
        self, *, invitation_id: UUID, status: str, accepted_by: UUID | None = None
    ) -> None:
        await self._session.execute(
            update(invitations)
            .where(invitations.c.id == invitation_id)
            .values(
                status=status,
                accepted_by=accepted_by,
                accepted_at=now() if accepted_by else None,
            )
        )
