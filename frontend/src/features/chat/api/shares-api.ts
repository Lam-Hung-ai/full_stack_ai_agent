import { sharesGetShare, sharesPublishShare, sharesRevokeShare } from "@/generated/api/hooks/shares/shares";
import type * as Api from "@/generated/api/model";

export type Share = Api.ShareResponse;

export function getShare(conversationId: string, signal?: AbortSignal) {
  return sharesGetShare(conversationId, { signal });
}

/** Publish the chat as it is now; the link stays the same. */
export function publishShare(conversationId: string) {
  return sharesPublishShare(conversationId);
}

export function revokeShare(conversationId: string) {
  return sharesRevokeShare(conversationId);
}
