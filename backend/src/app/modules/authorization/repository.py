from uuid import UUID

from sqlalchemy import RowMapping, and_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.database.generated_tables import (
    t_member_role_assignments as assignments,
)
from app.infrastructure.database.generated_tables import t_organization_roles as roles
from app.infrastructure.database.generated_tables import t_permissions as permissions
from app.infrastructure.database.generated_tables import (
    t_role_permissions as role_permissions,
)
from app.modules.authorization.catalog import Permission


class AuthorizationRepository:
    """Owns `permissions`. Reads the grants of a member through the role tables,
    which `organizations` owns and writes."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def upsert_permissions(self, catalog: tuple[Permission, ...]) -> None:
        statement = insert(permissions).values([item._asdict() for item in catalog])
        await self._session.execute(
            statement.on_conflict_do_update(
                index_elements=[permissions.c.resource, permissions.c.action],
                set_={"description": statement.excluded.description},
            )
        )

    async def catalog(self) -> list[RowMapping]:
        statement = select(
            permissions.c.resource, permissions.c.action, permissions.c.description
        ).order_by(permissions.c.resource, permissions.c.action)
        return list((await self._session.execute(statement)).mappings())

    async def member_permissions(self, *, member_id: UUID) -> set[str]:
        """Every `resource.action` the member's active roles grant."""
        statement = (
            self._granted(member_id)
            .with_only_columns(permissions.c.resource, permissions.c.action)
            .distinct()
        )
        rows = await self._session.execute(statement)
        return {f"{resource}.{action}" for resource, action in rows}

    async def member_has(self, *, member_id: UUID, resource: str, action: str) -> bool:
        """Union of grants from the member's active role assignments."""
        statement = (
            self._granted(member_id)
            .where(permissions.c.resource == resource, permissions.c.action == action)
            .limit(1)
        )
        return (await self._session.execute(statement)).first() is not None

    @staticmethod
    def _granted(member_id: UUID):
        return (
            select(permissions.c.action)
            .distinct()
            .select_from(assignments)
            .join(
                roles,
                and_(roles.c.id == assignments.c.role_id, roles.c.is_active.is_(True)),
            )
            .join(role_permissions, role_permissions.c.role_id == roles.c.id)
            .join(permissions, permissions.c.id == role_permissions.c.permission_id)
            .where(
                assignments.c.member_id == member_id,
                assignments.c.is_active.is_(True),
            )
        )
