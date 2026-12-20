import {
  conversationsGetParticipants,
  conversationsListSharedWithMe,
  conversationsPutParticipants,
} from "@/generated/api/hooks/conversations/conversations";
import { membersListMembers } from "@/generated/api/hooks/members/members";
import type * as Api from "@/generated/api/model";

export type Participant = Api.ParticipantResponse;
export type SharedConversation = Api.SharedConversationItem;
export type OrganizationMember = Api.MemberResponse;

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

const MEMBER_PAGE_SIZE = 100;

/** Every active member of the organization, to pick who joins a chat. */
export async function listOrganizationMembers(organizationId: string, signal?: AbortSignal) {
  const members: OrganizationMember[] = [];
  for (let page = 1; ; page++) {
    const result = await membersListMembers(
      organizationId,
      { page, page_size: MEMBER_PAGE_SIZE },
      { signal },
    );
    members.push(...result.data);
    if (!result.pagination.has_next_page) return members;
  }
}
