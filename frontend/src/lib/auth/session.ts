/**
 * Whether this tab holds a signed-in session.
 *
 * The session is two HttpOnly cookies set by the backend (an access token and a
 * refresh token), so JavaScript never sees a token and cannot say whether one is
 * still valid. This flag only says whether the user signed in or opened a
 * session in this tab; the client uses it to decide whether a 401 is worth a
 * refresh (an anonymous visitor's 401 is not).
 */
let signedIn = false;
const expiredListeners = new Set<() => void>();

export function isSignedIn(): boolean {
  return signedIn;
}

export function markSignedIn(): void {
  signedIn = true;
}

export function markSignedOut(): void {
  signedIn = false;
}

/** Called when the session can no longer be refreshed; returns an unsubscribe. */
export function onSessionExpired(listener: () => void): () => void {
  expiredListeners.add(listener);
  return () => {
    expiredListeners.delete(listener);
  };
}

export function notifySessionExpired(): void {
  markSignedOut();
  for (const listener of expiredListeners) listener();
}
