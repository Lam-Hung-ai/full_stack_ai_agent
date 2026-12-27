from uuid import UUID

from sqlalchemy import RowMapping, and_, func, insert, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.clock import now
from app.infrastructure.database.generated_tables import (
    t_member_role_assignments as assignments,
)
from app.infrastructure.database.generated_tables import (
    t_organization_members as members,
)
from app.infrastructure.database.generated_tables import t_organization_roles as roles
from app.infrastructure.database.generated_tables import t_users as users
from app.modules.organizations.role_repository import OWNER_ROLE


class MemberRepository:
    """Owns `organization_members`. Reads roles and accounts to describe a member."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def lock_organization(self, *, organization_id: UUID) -> None:
        """The lock every membership/role write takes by trigger: holding it
        first makes a check-then-write (last owner, pending invite) atomic."""
        await self._session.execute(
            text("SELECT pg_advisory_xact_lock(hashtextextended(:org, 0))"),
            {"org": str(organization_id)},
        )

    async def listing(
        self,
        *,
        organization_id: UUID,
        limit: int,
        offset: int,
        member_id: UUID | None = None,
    ) -> tuple[list[RowMapping], int]:
        """Active members with their active roles; `member_id` picks one."""
        held = (
            select(
                assignments.c.member_id,
                func.json_agg(
                    func.json_build_object(
                        "id",
                        roles.c.id,
                        "name",
                        roles.c.name,
                        "role_key",
                        roles.c.role_key,
                    )
                ).label("roles"),
            )
            .join(
                roles,
                and_(roles.c.id == assignments.c.role_id, roles.c.is_active.is_(True)),
            )
            .where(
                assignments.c.organization_id == organization_id,
                assignments.c.is_active.is_(True),
            )
            .group_by(assignments.c.member_id)
            .subquery()
        )
        where = [
            members.c.organization_id == organization_id,
            members.c.is_active.is_(True),
        ]
        if member_id is not None:
            where.append(members.c.id == member_id)
        total = (
            await self._session.execute(select(func.count()).where(*where))
        ).scalar_one()
        statement = (
            select(
                members.c.id,
                members.c.user_id,
                users.c.name,
                users.c.email,
                members.c.joined_at,
                func.coalesce(held.c.roles, text("'[]'::json")).label("roles"),
            )
            .join(users, users.c.id == members.c.user_id)
            .outerjoin(held, held.c.member_id == members.c.id)
            .where(*where)
            .order_by(func.lower(users.c.name), members.c.id)
            .limit(limit)
            .offset(offset)
        )
        return list((await self._session.execute(statement)).mappings()), total

    async def get(self, *, organization_id: UUID, member_id: UUID) -> RowMapping | None:
        """An active membership of the organization."""
        statement = select(members).where(
            members.c.organization_id == organization_id,
            members.c.id == member_id,
            members.c.is_active.is_(True),
        )
        return (await self._session.execute(statement)).mappings().one_or_none()

    async def by_user(
        self, *, organization_id: UUID, user_id: UUID
    ) -> RowMapping | None:
        """The user's membership row, active or not (one per user and org)."""
        statement = select(members).where(
            members.c.organization_id == organization_id,
            members.c.user_id == user_id,
        )
        return (await self._session.execute(statement)).mappings().one_or_none()

    async def has_active_email(self, *, organization_id: UUID, email: str) -> bool:
        statement = (
            select(members.c.id)
            .join(users, users.c.id == members.c.user_id)
            .where(
                members.c.organization_id == organization_id,
                members.c.is_active.is_(True),
                users.c.email == email,
            )
            .limit(1)
        )
        return (await self._session.execute(statement)).first() is not None

    async def add(self, *, organization_id: UUID, user_id: UUID) -> UUID:
        statement = (
            insert(members)
            .values(organization_id=organization_id, user_id=user_id)
            .returning(members.c.id)
        )
        return (await self._session.execute(statement)).scalar_one()

    async def reactivate(self, *, organization_id: UUID, member_id: UUID) -> None:
        await self._session.execute(
            update(members)
            .where(
                members.c.organization_id == organization_id, members.c.id == member_id
            )
            .values(is_active=True, left_at=None, joined_at=now())
        )

    async def deactivate(self, *, organization_id: UUID, member_id: UUID) -> None:
        """End a membership. Its roles go too (`RoleRepository.set_roles`):
        rejoining starts as a plain member."""
        await self._session.execute(
            update(members)
            .where(
                members.c.organization_id == organization_id, members.c.id == member_id
            )
            .values(is_active=False, left_at=now())
        )

    async def active_owners(self, *, organization_id: UUID) -> set[UUID]:
        statement = (
            select(members.c.id)
            .join(
                assignments,
                and_(
                    assignments.c.member_id == members.c.id,
                    assignments.c.is_active.is_(True),
                ),
            )
            .join(
                roles,
                and_(roles.c.id == assignments.c.role_id, roles.c.is_active.is_(True)),
            )
            .where(
                members.c.organization_id == organization_id,
                members.c.is_active.is_(True),
                roles.c.role_key == OWNER_ROLE,
            )
        )
        return set((await self._session.execute(statement)).scalars())
