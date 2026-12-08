/**
 * The one transport behind the generated API client (`src/generated/api`).
 *
 * Orval calls `apiFetch(url, init)` with a path that already carries its query
 * string and an `init` with the method, headers and a JSON-encoded body. It
 * returns the response body, so a generated function resolves with the data
 * itself (`includeHttpResponseReturnType: false`) and rejects with an
 * `ApiError` for anything but 2xx.
 *
 * It runs in two places:
 * - In the browser it adds the origin (same origin, through the Next rewrite)
 *   and the session (`fetchOk`: Bearer token, one shared refresh on a 401).
 * - On the server (a Server Component or `generateMetadata`) it calls FastAPI
 *   directly at `BACKEND_URL`, read when the server runs. It adds no session:
 *   a caller that needs one passes it in `init.headers`, and a server render
 *   never refreshes a token (see docs/frontend-session-cookie-plan.md).
 *
 * Streams (the chat's server-sent events) are not generated; see
 * `orval/drop-streams.mjs`.
 */
import { env } from "@/config/env";
import { toApiError, type ApiError } from "./api-error";
import { fetchOk } from "./client";

const isServer = typeof window === "undefined";

async function serverFetch(url: string, init: RequestInit): Promise<Response> {
  const origin = (process.env.BACKEND_URL ?? "http://localhost:8000").replace(/\/+$/, "");
  const response = await fetch(`${origin}${url}`, { ...init, cache: "no-store" });
  if (!response.ok) throw await toApiError(response);
  return response;
}

export const apiFetch = async <T>(url: string, init: RequestInit = {}): Promise<T> => {
  const response = isServer ? await serverFetch(url, init) : await fetchOk(`${env.apiUrl}${url}`, init);
  if (response.status === 204) return undefined as T;
  const type = response.headers.get("Content-Type") ?? "";
  if (type.includes("application/json")) return (await response.json()) as T;
  return (await response.blob()) as T;
};

/** The error type of every generated query and mutation. */
// eslint-disable-next-line @typescript-eslint/no-unused-vars
export type ErrorType<TError> = ApiError;

/** The body type of every generated mutation. */
export type BodyType<TBody> = TBody;
