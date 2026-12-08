import { sharesCopyShare, sharesShareFile, sharesViewShare } from "@/generated/api/hooks/shares/shares";
import type * as Api from "@/generated/api/model";

export type SharedConversation = Api.SharedConversation;
export type SharedTurn = Api.SharedTurn;
export type CopyResult = Api.CopyResponse;

// The generated URLs do not encode path segments, and a share token is free text.
const segment = (value: string) => encodeURIComponent(value);

export function getSharedConversation(token: string, signal?: AbortSignal) {
  return sharesViewShare(segment(token), { signal });
}

export function getSharedFileLink(token: string, fileId: string, signal?: AbortSignal) {
  return sharesShareFile(segment(token), fileId, { signal });
}

/** Same `clientRequestId` again returns the same copy (a retry). */
export function copySharedConversation(token: string, clientRequestId: string) {
  return sharesCopyShare(segment(token), { client_request_id: clientRequestId });
}
