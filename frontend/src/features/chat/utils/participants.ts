import type { OrganizationMember, Participant } from "../api/participants-api";

/** Members a chat may have besides its owner (the server says the same, 422). */
export const MAX_INVITED = 20;

/** The invited members' ids, as PUT participants takes them (never the owner). */
export function invitedIds(participants: readonly Participant[]): string[] {
  return participants.filter((item) => !item.is_owner).map((item) => item.user_id);
}

/** Members who can still be added: not the owner, not already in the chat. */
export function invitableMembers(
  members: readonly OrganizationMember[],
  excludedUserIds: readonly string[],
): OrganizationMember[] {
  const excluded = new Set(excludedUserIds);
  return members.filter((member) => !excluded.has(member.user_id));
}

/**
 * Whether more than one person sees the chat: the caller was invited into
 * it, or as its owner invited someone. Shared chats show who sent each
 * message and are polled for what the others do.
 */
export function isSharedChat(
  isOwner: boolean | undefined,
  participants: readonly Participant[] | undefined,
): boolean {
  if (isOwner === false) return true;
  return (participants?.length ?? 0) > 1;
}
