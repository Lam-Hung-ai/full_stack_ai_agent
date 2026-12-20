import type { ConversationFilter } from "../types/chat.types";

/** Plain module: the server page seeds the cache under these keys. */
export const chatKeys = {
  // Workspace-scoped, so switching workspace drops them (WorkspaceMenu).
  conversations: (workspaceId: string) => ["workspaces", workspaceId, "conversations"] as const,
  conversationList: (workspaceId: string, filter: ConversationFilter) =>
    [...chatKeys.conversations(workspaceId), filter] as const,
  conversationSearch: (workspaceId: string, term: string) =>
    [...chatKeys.conversations(workspaceId), "search", term] as const,
  folders: (workspaceId: string) => ["workspaces", workspaceId, "folders"] as const,
  conversation: (conversationId: string) => ["conversations", conversationId, "detail"] as const,
  histories: (conversationId: string) => ["conversations", conversationId, "messages"] as const,
  participants: (conversationId: string) =>
    ["conversations", conversationId, "participants"] as const,
  /** Across workspaces: chats of others the user was invited into. */
  sharedWithMe: () => ["conversations", "shared-with-me"] as const,
  /** Who may be invited into a chat of the organization. */
  organizationMembers: (organizationId: string) =>
    ["organizations", organizationId, "chat-members"] as const,
  /** `fromTurnId` null is the saved branch. */
  history: (conversationId: string, fromTurnId: string | null) =>
    [...chatKeys.histories(conversationId), fromTurnId] as const,
};
