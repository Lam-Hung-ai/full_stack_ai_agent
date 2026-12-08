"use client";

import { useQuery } from "@tanstack/react-query";
import { markSignedIn } from "@/lib/auth/session";
import { startSession } from "../api/auth-api";
import { sessionKey } from "../utils/session-key";

export { sessionKey };

/**
 * The session opened from the refresh cookie on page load. Fetched once:
 * every call rotates the cookie, so it is never refetched in the background.
 */
export function useSession() {
  const session = useQuery({
    queryKey: sessionKey,
    // No abort signal: the server rotates the refresh cookie as soon as the
    // request arrives, so an aborted call would lose the new cookie and the
    // next attempt would present an already rotated one.
    queryFn: async () => {
      const session = await startSession();
      markSignedIn();
      return session;
    },
    staleTime: Infinity,
    gcTime: Infinity,
    retry: false,
    refetchOnReconnect: false,
  });
  // A session the server already opened (the app layout seeds it) never runs
  // the query above, so say here that this tab is signed in: a later 401 is
  // then renewed. Idempotent; set before any child's query can fail.
  if (session.isSuccess) markSignedIn();
  return session;
}
