/**
 * Public runtime configuration, read and validated in one place.
 *
 * `NEXT_PUBLIC_API_URL` is the FastAPI origin. Empty means same origin: the
 * browser calls `/api/v1/...` on the Next.js host, which keeps the session
 * cookies first-party when a rewrite or proxy forwards it. The session is two
 * HttpOnly cookies (`SameSite=Lax` and `Strict`), so it only works when the
 * page and the API share a site; pointing this at another site's origin signs
 * nobody in.
 */
export const env = {
  apiUrl: (process.env.NEXT_PUBLIC_API_URL ?? "").replace(/\/+$/, ""),
} as const;
