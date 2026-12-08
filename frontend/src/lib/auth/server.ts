import "server-only";
import { cookies } from "next/headers";
import { ACCESS_COOKIE } from "./cookies";

/**
 * `Authorization` for a call the Next server makes for the signed-in user, from
 * the access cookie of the request; `null` when there is no session.
 *
 * The cookie goes to FastAPI as a bearer header, not as a cookie, so the call
 * takes the bearer path (no CSRF check) and is never mistaken for the browser's.
 * It may hold an expired token: the caller then gets a 401, treats it as "not
 * signed in" and renders without data. A server render never refreshes a token;
 * the browser does, once the page is up.
 */
export async function serverAuthHeaders(): Promise<Record<string, string> | null> {
  const token = (await cookies()).get(ACCESS_COOKIE)?.value;
  return token ? { Authorization: `Bearer ${token}` } : null;
}
