"use client";

import { useRef } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { v7 as uuidv7 } from "uuid";
import { copySharedConversation, getSharedConversation } from "../api/shares-api";
import { shareKey } from "../utils/share-key";

export { shareKey };

/** `ready`: wait until the session is known, so a member's token is sent. */
export function useSharedConversation(token: string, viewerId: string | null, ready: boolean) {
  return useQuery({
    queryKey: shareKey(token, viewerId),
    queryFn: ({ signal }) => getSharedConversation(token, signal),
    enabled: ready,
    // A share is a published snapshot: what the server rendered stays valid.
    staleTime: 60_000,
    // From the anonymous page to the signed-in one: keep what is shown while
    // the member's version loads. Never carry one signed-in viewer's data over
    // to another.
    placeholderData: (previous, previousQuery) =>
      previousQuery?.queryKey[2] === "anonymous" ? previous : undefined,
  });
}

export function useCopySharedConversation(token: string) {
  // One id for this page: pressing again after a failure resumes that copy.
  const requestId = useRef(uuidv7());
  return useMutation({ mutationFn: () => copySharedConversation(token, requestId.current) });
}
