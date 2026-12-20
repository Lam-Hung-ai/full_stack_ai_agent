import {
  conversationsGetParticipantCandidates,
  conversationsGetParticipants,
  conversationsListSharedWithMe,
  conversationsPutParticipants,
} from "@/generated/api/hooks/conversations/conversations";
import type * as Api from "@/generated/api/model";

export type Participant = Api.ParticipantResponse;
export type SharedConversation = Api.SharedConversationItem;
export type SharedConversationList = Api.SharedConversationListResponse;
/** Someone the owner may invite: an active member of the chat's organization. */
export type OrganizationMember = { user_id: string; name: string; email: string };

/** The owner first, then the members invited into the chat. */
export function getParticipants(conversationId: string, signal?: AbortSignal) {
  return conversationsGetParticipants(conversationId, { signal });
}

/** Owner only: the whole list of invited members (never the owner). */
export function setParticipants(conversationId: string, userIds: string[]) {
  return conversationsPutParticipants(conversationId, { user_ids: userIds });
}

/** Most shared chats a sidebar shows; the newest activity first. */
export const SHARED_PAGE_SIZE = 50;

export function listSharedWithMe(signal?: AbortSignal) {
  return conversationsListSharedWithMe({ page: 1, page_size: SHARED_PAGE_SIZE }, { signal });
}

/**
 * Who the owner may invite into the chat: the organization's active members,
 * not the owner. Owner only (403 for a participant); it needs no
 * `member.manage`, so an owner with the plain member role can share.
 */
export async function listOrganizationMembers(conversationId: string, signal?: AbortSignal) {
  const result = await conversationsGetParticipantCandidates(conversationId, { signal });
  return result.data.map(
    (row): OrganizationMember => ({ user_id: row.user_id, name: row.display_name, email: row.email }),
  );
}
