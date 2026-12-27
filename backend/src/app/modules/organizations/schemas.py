from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, Field, StringConstraints, model_validator

from app.common.pagination import Pagination
from app.common.schemas import EmailInput, Input, Name, TokenInput
from app.modules.auth.schemas import Password

InvitationStatus = Literal["pending", "accepted", "revoked", "expired"]
PermissionKey = Annotated[
    str, StringConstraints(pattern=r"^[a-z][a-z0-9_]*\.[a-z][a-z0-9_]*$")
]
Description = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]


class OrganizationCreate(Input):
    name: Name


class OrganizationUpdate(Input):
    name: Name


class OrganizationResponse(BaseModel):
    id: UUID
    name: str
    workspace_id: UUID
    created_at: datetime
    #: What the current member may do here, as `resource.action` keys; the
    #: UI shows admin screens by them, the API checks again on every call.
    permissions: list[str]
    is_owner: bool


# Roles


class RoleResponse(BaseModel):
    id: UUID
    name: str
    #: owner, admin or member for the roles every organization starts with.
    role_key: str | None
    description: str | None
    permissions: list[str]
    #: Active members holding the role.
    member_count: int
    #: The owner role always holds every permission and cannot be changed.
    locked: bool


class RoleListResponse(BaseModel):
    data: list[RoleResponse]


class RoleCreate(Input):
    name: Name
    description: Description | None = None
    permissions: list[PermissionKey] = []


class RoleUpdate(Input):
    """Built-in roles keep their name; only their permissions change."""

    name: Name | None = None
    description: Description | None = None
    permissions: list[PermissionKey] | None = None

    @model_validator(mode="after")
    def _something_to_change(self) -> RoleUpdate:
        if not self.model_fields_set:
            raise ValueError("Nothing to update")
        return self


# Members


class MemberRole(BaseModel):
    id: UUID
    name: str
    role_key: str | None


class MemberResponse(BaseModel):
    id: UUID
    user_id: UUID
    name: str
    email: str
    joined_at: datetime
    roles: list[MemberRole]


class MemberListResponse(BaseModel):
    data: list[MemberResponse]
    pagination: Pagination


class MemberUpdate(Input):
    """The member's roles after the change, all of them."""

    role_ids: list[UUID] = Field(min_length=1, max_length=50)


# Invitations


class InvitationCreate(EmailInput):
    """Invitees join with the member role; roles change after they join."""


class InvitationResponse(BaseModel):
    id: UUID
    email: str
    status: InvitationStatus
    expires_at: datetime
    created_at: datetime
    invited_by_name: str


class InvitationListResponse(BaseModel):
    data: list[InvitationResponse]


class InvitationPreview(BaseModel):
    """What the invitation page shows before the invitee acts."""

    organization_name: str
    email: str
    status: InvitationStatus
    #: Whether to offer signing in (an account exists) or creating one.
    account_exists: bool


class InvitationRegister(TokenInput):
    """Create the invited email's account and join in one step."""

    name: Name
    password: Password


class JoinedOrganization(BaseModel):
    organization_id: UUID
    workspace_id: UUID
