from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True)
class Principal:
    """The authenticated user of a request. Carries no workspace: that is
    resolved per request by the workspace dependency or from the resource."""

    id: UUID
    family_id: UUID
    name: str
    email: str
    is_superuser: bool
