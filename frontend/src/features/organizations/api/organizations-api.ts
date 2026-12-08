import { allPages, MAX_PAGE_SIZE } from "@/lib/api";
import {
  membersAcceptInvitation,
  membersInvite,
  membersLeaveOrganization,
  membersListInvitations,
  membersListMembers,
  membersPreviewInvitation,
  membersRegisterWithInvitation,
  membersRemoveMember,
  membersRevokeInvitation,
  membersUpdateMember,
} from "@/generated/api/hooks/members/members";
import {
  organizationsCreateOrganization,
  organizationsGetOrganization,
  organizationsUpdateOrganization,
} from "@/generated/api/hooks/organizations/organizations";
import {
  rolesCreateRole,
  rolesDeleteRole,
  rolesListPermissions,
  rolesListRoles,
  rolesUpdateRole,
} from "@/generated/api/hooks/roles/roles";
import type { RoleCreateInput, RoleUpdateInput } from "../types/organization.types";

export function createOrganization(name: string) {
  return organizationsCreateOrganization({ name });
}

export function getOrganization(organizationId: string, signal?: AbortSignal) {
  return organizationsGetOrganization(organizationId, { signal });
}

export function renameOrganization(organizationId: string, name: string) {
  return organizationsUpdateOrganization(organizationId, { name });
}

export function leaveOrganization(organizationId: string) {
  return membersLeaveOrganization(organizationId);
}

export function getMembers(organizationId: string, signal?: AbortSignal) {
  return allPages((page) =>
    membersListMembers(organizationId, { page, page_size: MAX_PAGE_SIZE }, { signal }),
  );
}

export function updateMemberRoles(organizationId: string, memberId: string, roleIds: string[]) {
  return membersUpdateMember(organizationId, memberId, { role_ids: roleIds });
}

export function removeMember(organizationId: string, memberId: string) {
  return membersRemoveMember(organizationId, memberId);
}

export function getInvitations(organizationId: string, signal?: AbortSignal) {
  return membersListInvitations(organizationId, { signal });
}

export function createInvitation(organizationId: string, email: string) {
  return membersInvite(organizationId, { email });
}

export function revokeInvitation(organizationId: string, invitationId: string) {
  return membersRevokeInvitation(organizationId, invitationId);
}

export function getRoles(organizationId: string, signal?: AbortSignal) {
  return rolesListRoles(organizationId, { signal });
}

export function createRole(organizationId: string, input: RoleCreateInput) {
  return rolesCreateRole(organizationId, input);
}

export function updateRole(organizationId: string, roleId: string, input: RoleUpdateInput) {
  return rolesUpdateRole(organizationId, roleId, input);
}

export function deleteRole(organizationId: string, roleId: string) {
  return rolesDeleteRole(organizationId, roleId);
}

export function getPermissions(signal?: AbortSignal) {
  return rolesListPermissions({ signal });
}

// Invitation links: the token goes in the body, never in an API URL.

export function previewInvitation(token: string) {
  return membersPreviewInvitation({ token });
}

export function acceptInvitation(token: string) {
  return membersAcceptInvitation({ token });
}

export function registerWithInvitation(input: { token: string; name: string; password: string }) {
  return membersRegisterWithInvitation(input);
}
