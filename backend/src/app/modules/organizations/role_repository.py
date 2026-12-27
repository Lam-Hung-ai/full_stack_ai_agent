"""Roles of an organization, what they grant and who holds them."""

from typing import Any
from uuid import UUID

from sqlalchemy import (
    RowMapping,
    Text,
    and_,
    delete,
    func,
    literal,
    select,
    tuple_,
    update,
)
from sqlalchemy.dialects.postgresql import aggregate_order_by, array, array_agg, insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.database.generated_tables import (
    t_member_role_assignments as assignments,
)
from app.infrastructure.database.generated_tables import (
    t_organization_members as members,
)
from app.infrastructure.database.generated_tables import t_organization_roles as roles
from app.infrastructure.database.generated_tables import t_permissions as permissions
from app.infrastructure.database.generated_tables import (
    t_role_permissions as role_permissions,
)

#: The role that holds every permission; an organization always has a holder.
OWNER_ROLE = "owner"


class RoleRepository:
    """Owns `organization_roles`, `role_permissions` and
    `member_role_assignments`. Reads `permissions` (authorization)."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def roles(
        self, *, organization_id: UUID, role_id: UUID | None = None
    ) -> list[RowMapping]:
        """Roles with their permission keys and active member count."""
        granted = (
            select(
                role_permissions.c.role_id,
                array_agg(
                    aggregate_order_by(
                        permissions.c.resource + "." + permissions.c.action,
                        permissions.c.resource,
                        permissions.c.action,
                    )
                ).label("permissions"),
            )
            .join(permissions, permissions.c.id == role_permissions.c.permission_id)
            .group_by(role_permissions.c.role_id)
            .subquery()
        )
        holders = (
            select(assignments.c.role_id, func.count().label("member_count"))
            .join(
                members,
                and_(
                    members.c.id == assignments.c.member_id,
                    members.c.is_active.is_(True),
                ),
            )
            .where(
                assignments.c.organization_id == organization_id,
                assignments.c.is_active.is_(True),
            )
            .group_by(assignments.c.role_id)
            .subquery()
        )
        statement = (
            select(
                roles.c.id,
                roles.c.name,
                roles.c.role_key,
                roles.c.description,
                func.coalesce(granted.c.permissions, array([], type_=Text)).label(
                    "permissions"
                ),
                func.coalesce(holders.c.member_count, 0).label("member_count"),
            )
            .outerjoin(granted, granted.c.role_id == roles.c.id)
            .outerjoin(holders, holders.c.role_id == roles.c.id)
            .where(
                roles.c.organization_id == organization_id,
                roles.c.is_active.is_(True),
            )
            # Built-in roles first, in rank order, then the rest by name.
            .order_by(
                func.array_position(
                    array([OWNER_ROLE, "admin", "member"]), roles.c.role_key
                ).nulls_last(),
                func.lower(roles.c.name),
            )
        )
        if role_id is not None:
            statement = statement.where(roles.c.id == role_id)
        return list((await self._session.execute(statement)).mappings())

    async def name_taken(
        self, *, organization_id: UUID, name: str, except_id: UUID | None = None
    ) -> bool:
        statement = select(roles.c.id).where(
            roles.c.organization_id == organization_id,
            func.lower(roles.c.name) == name.lower(),
        )
        if except_id is not None:
            statement = statement.where(roles.c.id != except_id)
        return (await self._session.execute(statement.limit(1))).first() is not None

    async def create_role(
        self, *, organization_id: UUID, name: str, description: str | None
    ) -> UUID:
        statement = (
            insert(roles)
            .values(organization_id=organization_id, name=name, description=description)
            .returning(roles.c.id)
        )
        return (await self._session.execute(statement)).scalar_one()

    async def update_role(
        self, *, organization_id: UUID, role_id: UUID, values: dict[str, Any]
    ) -> None:
        await self._session.execute(
            update(roles)
            .where(roles.c.organization_id == organization_id, roles.c.id == role_id)
            .values(**values)
        )

    async def set_role_permissions(self, *, role_id: UUID, keys: set[str]) -> None:
        await self._session.execute(
            delete(role_permissions).where(role_permissions.c.role_id == role_id)
        )
        if not keys:
            return
        pairs = [tuple(key.split(".", 1)) for key in keys]
        await self._session.execute(
            insert(role_permissions).from_select(
                ["role_id", "permission_id"],
                select(literal(role_id), permissions.c.id).where(
                    tuple_(permissions.c.resource, permissions.c.action).in_(pairs)
                ),
            )
        )

    async def delete_role(self, *, organization_id: UUID, role_id: UUID) -> None:
        """Assignments go with the role (their FK restricts the delete)."""
        await self._session.execute(
            delete(assignments).where(
                assignments.c.organization_id == organization_id,
                assignments.c.role_id == role_id,
            )
        )
        await self._session.execute(
            delete(roles).where(
                roles.c.organization_id == organization_id, roles.c.id == role_id
            )
        )

    async def grant_all_to_owner_roles(self) -> None:
        """Owner roles hold the whole catalog, including permissions added
        after their organization was created (QD-24, RR-15)."""
        await self._session.execute(
            insert(role_permissions)
            .from_select(
                ["role_id", "permission_id"],
                select(roles.c.id, permissions.c.id)
                .select_from(roles)
                .join(permissions, literal(True))
                .where(roles.c.role_key == OWNER_ROLE),
            )
            .on_conflict_do_nothing()
        )

    async def member_role_keys(self, *, member_id: UUID) -> set[str]:
        statement = (
            select(roles.c.role_key)
            .join(assignments, assignments.c.role_id == roles.c.id)
            .where(
                assignments.c.member_id == member_id,
                assignments.c.is_active.is_(True),
                roles.c.is_active.is_(True),
                roles.c.role_key.is_not(None),
            )
        )
        return set((await self._session.execute(statement)).scalars())

    async def active_roles(
        self, *, organization_id: UUID, role_ids: set[UUID]
    ) -> list[RowMapping]:
        statement = select(roles.c.id, roles.c.role_key).where(
            roles.c.organization_id == organization_id,
            roles.c.is_active.is_(True),
            roles.c.id.in_(role_ids),
        )
        return list((await self._session.execute(statement)).mappings())

    async def held_roles(
        self, *, organization_id: UUID, member_id: UUID
    ) -> list[RowMapping]:
        statement = (
            select(roles.c.id, roles.c.role_key)
            .join(assignments, assignments.c.role_id == roles.c.id)
            .where(
                assignments.c.organization_id == organization_id,
                assignments.c.member_id == member_id,
                assignments.c.is_active.is_(True),
                roles.c.is_active.is_(True),
            )
        )
        return list((await self._session.execute(statement)).mappings())

    async def role_by_key(self, *, organization_id: UUID, role_key: str) -> UUID:
        statement = select(roles.c.id).where(
            roles.c.organization_id == organization_id, roles.c.role_key == role_key
        )
        return (await self._session.execute(statement)).scalar_one()

    async def set_roles(
        self, *, organization_id: UUID, member_id: UUID, role_ids: set[UUID]
    ) -> None:
        """Exactly these roles active; assignment rows are reused, not deleted."""
        await self._session.execute(
            update(assignments)
            .where(
                assignments.c.organization_id == organization_id,
                assignments.c.member_id == member_id,
                assignments.c.role_id.not_in(role_ids),
                assignments.c.is_active.is_(True),
            )
            .values(is_active=False)
        )
        if not role_ids:
            return
        statement = insert(assignments).values(
            [
                {
                    "organization_id": organization_id,
                    "member_id": member_id,
                    "role_id": r,
                }
                for r in role_ids
            ]
        )
        await self._session.execute(
            statement.on_conflict_do_update(
                index_elements=[
                    assignments.c.organization_id,
                    assignments.c.member_id,
                    assignments.c.role_id,
                ],
                set_={"is_active": True},
                where=assignments.c.is_active.is_(False),
            )
        )
