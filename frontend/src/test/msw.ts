/**
 * Mock Service Worker for unit tests that should exercise real `fetch` calls
 * instead of replacing `fetch` by hand.
 *
 * Opt in per test file with `setupMsw()`; an unhandled request (frame) fails the test.
 * Node's `fetch` needs absolute URLs, so a test that goes through
 * `lib/api/client` stubs `NEXT_PUBLIC_API_URL` and imports the client afterwards
 * (see `client.msw.test.ts`).
 */
import { afterAll, afterEach, beforeAll } from "vitest";
import { setupServer } from "msw/node";

export const server = setupServer();

export function setupMsw(): void {
  beforeAll(() => server.listen({ onUnhandledFrame: "error" }));
  afterEach(() => server.resetHandlers());
  afterAll(() => server.close());
}
