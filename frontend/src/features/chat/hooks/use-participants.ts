"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  getParticipants,
  listOrganizationMembers,
  listSharedWithMe,
  setParticipants,
} from "../api/participants-api";
import { chatKeys } from "../utils/chat-keys";

/** How often the sidebar looks again for chats shared or unshared with the user. */
const SHARED_REFRESH_MS = 30_000;

/** Who is in a chat: the owner first, then the invited members. */
export function useParticipants(conversationId: string, enabled = true) {
  return useQuery({
    queryKey: chatKeys.participants(conversationId),
    queryFn: ({ signal }) => getParticipants(conversationId, signal),
    enabled,
  });
}

/** Owner only: invite or remove members by sending the whole new list. */
export function useSetParticipants(conversationId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (userIds: string[]) => setParticipants(conversationId, userIds),
    onSuccess: (participants) =>
      queryClient.setQueryData(chatKeys.participants(conversationId), participants),
  });
}

/** Chats of other members the user was invited into. */
export function useSharedWithMe() {
  return useQuery({
    queryKey: chatKeys.sharedWithMe(),
    queryFn: ({ signal }) => listSharedWithMe(signal),
    refetchInterval: SHARED_REFRESH_MS,
  });
}

/** The organization's active members, to pick who joins a chat. */
export function useOrganizationMembers(organizationId: string | null | undefined, enabled = true) {
  return useQuery({
    queryKey: chatKeys.organizationMembers(organizationId ?? ""),
    queryFn: ({ signal }) => listOrganizationMembers(organizationId!, signal),
    enabled: enabled && !!organizationId,
  });
}
