import { send } from "@/lib/api";
import {
  conversationsCreateConversation,
  conversationsDeleteConversation,
  conversationsGetConversation,
  conversationsGetHistory,
  conversationsListConversations,
  conversationsSearchConversations,
  conversationsStopTurn,
  conversationsUpdateConversation,
} from "@/generated/api/hooks/conversations/conversations";
import { attachmentName } from "@/lib/download";
import type {
  ConversationFilter,
  ConversationUpdate,
} from "../types/chat.types";

function filterQuery(filter: ConversationFilter) {
  switch (filter.kind) {
    case "pinned":
      return { unfiled: true, pinned: true };
    case "recent":
      return { unfiled: true, pinned: false, sort: filter.sort };
    case "folder":
      return { folder_id: filter.folderId };
    case "archived":
      return { archived: true, sort: filter.sort };
  }
}

/** Chats per page; the next page loads when the list is scrolled to its end. */
export const CONVERSATION_PAGE_SIZE = 20;

export function listConversations(
  workspaceId: string,
  filter: ConversationFilter,
  page: number,
  signal?: AbortSignal,
) {
  return conversationsListConversations(
    workspaceId,
    { page, page_size: CONVERSATION_PAGE_SIZE, ...filterQuery(filter) },
    { signal },
  );
}

/** Own chats of the workspace matching `q` by title or message text. */
export function searchConversations(
  workspaceId: string,
  q: string,
  page: number,
  signal?: AbortSignal,
) {
  return conversationsSearchConversations(
    workspaceId,
    { q, page, page_size: CONVERSATION_PAGE_SIZE },
    { signal },
  );
}

export function getConversation(conversationId: string, signal?: AbortSignal) {
  return conversationsGetConversation(conversationId, { signal });
}

export function createConversation(workspaceId: string) {
  return conversationsCreateConversation(workspaceId, {});
}

export function updateConversation(conversationId: string, changes: ConversationUpdate) {
  return conversationsUpdateConversation(conversationId, changes);
}

export function deleteConversation(conversationId: string) {
  return conversationsDeleteConversation(conversationId);
}

/** The saved branch, or with `fromTurnId` the branch through that message. */
export function getHistory(
  conversationId: string,
  { fromTurnId, signal }: { fromTurnId?: string | null; signal?: AbortSignal } = {},
) {
  // The generated query string would send a null as the text "null".
  return conversationsGetHistory(
    conversationId,
    { from_turn_id: fromTurnId ?? undefined },
    { signal },
  );
}

export function stopAssistant(conversationId: string, assistantTurnId: string) {
  return conversationsStopTurn(conversationId, assistantTurnId);
}

/** The caller's own chats of the workspace as a zip, with its file name. */
export async function exportConversations(workspaceId: string) {
  const response = await send(`/api/v1/workspaces/${workspaceId}/export`);
  return {
    blob: await response.blob(),
    name: attachmentName(response.headers.get("Content-Disposition"), "chat-export.zip"),
  };
}
