import { afterEach, describe, expect, it, vi } from "vitest";
import { isSignedIn, markSignedIn, markSignedOut, onSessionExpired } from "@/lib/auth/session";
import { ApiError } from "./api-error";
import { apiClient, apiUrl } from "./client";

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("apiUrl", () => {
  it("drops empty query values", () => {
    expect(apiUrl("/api/v1/x", { a: 1, b: undefined, c: null, d: "y" })).toBe(
      "/api/v1/x?a=1&d=y",
    );
  });
});

describe("apiClient", () => {
  it("sends JSON with credentials and parses the response", async () => {
    const fetchMock = vi.fn(async () => Response.json({ ok: true }));
    vi.stubGlobal("fetch", fetchMock);

    await expect(apiClient("/api/v1/x", { method: "POST", body: { a: 1 } })).resolves.toEqual({
      ok: true,
    });
    const [, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit];
    expect(init.credentials).toBe("include");
    expect(new Headers(init.headers).get("Content-Type")).toBe("application/json");
    expect(init.body).toBe('{"a":1}');
  });

  it("resolves undefined for 204", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response(null, { status: 204 })));
    await expect(apiClient("/api/v1/x", { method: "DELETE" })).resolves.toBeUndefined();
  });

  it("maps the FastAPI error contract", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () =>
        Response.json(
          { error: { code: "demo_conflict", message: "Xung đột", request_id: "r1" } },
          { status: 409 },
        ),
      ),
    );
    const error = await apiClient("/api/v1/x").catch((caught: unknown) => caught);
    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({
      status: 409,
      code: "demo_conflict",
      message: "Xung đột",
      requestId: "r1",
    });
  });

  it("tolerates a non-JSON error body", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => new Response("<html>", { status: 502, headers: { "x-request-id": "r2" } })),
    );
    await expect(apiClient("/api/v1/x")).rejects.toMatchObject({
      status: 502,
      code: "http_error",
      requestId: "r2",
    });
  });

  it("reports a network failure as status 0", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => Promise.reject(new TypeError("Failed to fetch"))));
    await expect(apiClient("/api/v1/x")).rejects.toMatchObject({
      status: 0,
      code: "network_error",
    });
  });
});

describe("apiClient with a session", () => {
  afterEach(() => {
    markSignedOut();
  });

  it("sends the session cookies, tells the backend it is a page and holds no token", async () => {
    markSignedIn();
    const fetchMock = vi.fn(async () => Response.json({}));
    vi.stubGlobal("fetch", fetchMock);
    await apiClient("/api/v1/users/me");
    const [, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit];
    expect(init.credentials).toBe("include");
    const headers = new Headers(init.headers);
    expect(headers.get("X-Session-Mode")).toBe("cookie");
    expect(headers.has("Authorization")).toBe(false);
  });

  it("refreshes once for concurrent 401s and replays each request", async () => {
    markSignedIn();
    let refreshes = 0;
    let fresh = false;
    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: string) => {
        if (url.endsWith("/api/v1/auth/refresh")) {
          refreshes += 1;
          fresh = true; // the new access cookie the browser now holds
          return Response.json({ access_token: null, expires_in: 900 });
        }
        return fresh
          ? Response.json({ ok: true })
          : Response.json({ error: { code: "invalid_access_token" } }, { status: 401 });
      }),
    );

    const results = await Promise.all([apiClient("/api/v1/a"), apiClient("/api/v1/b")]);
    expect(results).toEqual([{ ok: true }, { ok: true }]);
    expect(refreshes).toBe(1);
    expect(isSignedIn()).toBe(true);
  });

  it("asks for the refresh as a page, so the new access token is a cookie", async () => {
    markSignedIn();
    const calls: [string, RequestInit][] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: string, init: RequestInit) => {
        calls.push([url, init]);
        return url.endsWith("/api/v1/auth/refresh")
          ? Response.json({ access_token: null, expires_in: 900 })
          : calls.length === 1
            ? Response.json({ error: { code: "invalid_access_token" } }, { status: 401 })
            : Response.json({});
      }),
    );

    await apiClient("/api/v1/a");

    const refresh = calls.find(([url]) => url.endsWith("/api/v1/auth/refresh"));
    expect(refresh?.[1].method).toBe("POST");
    expect(new Headers(refresh?.[1].headers).get("X-Session-Mode")).toBe("cookie");
  });

  it("reports an expired session when the refresh fails", async () => {
    markSignedIn();
    const expired = vi.fn();
    const unsubscribe = onSessionExpired(expired);
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => Response.json({ error: { code: "x" } }, { status: 401 })),
    );
    await expect(apiClient("/api/v1/a")).rejects.toMatchObject({ status: 401 });
    expect(expired).toHaveBeenCalledOnce();
    expect(isSignedIn()).toBe(false);
    unsubscribe();
  });

  it("keeps the session when the refresh gets no answer", async () => {
    markSignedIn();
    const expired = vi.fn();
    const unsubscribe = onSessionExpired(expired);
    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: string) =>
        url.endsWith("/api/v1/auth/refresh")
          ? new Response("Bad gateway", { status: 502 })
          : Response.json({ error: { code: "x" } }, { status: 401 }),
      ),
    );
    await expect(apiClient("/api/v1/a")).rejects.toMatchObject({ status: 0, code: "network_error" });
    expect(expired).not.toHaveBeenCalled();
    expect(isSignedIn()).toBe(true);
    unsubscribe();
  });

  it("does not refresh for auth endpoints or anonymous requests", async () => {
    const fetchMock = vi.fn(async () =>
      Response.json({ error: { code: "invalid_credentials" } }, { status: 401 }),
    );
    vi.stubGlobal("fetch", fetchMock);
    await expect(apiClient("/api/v1/auth/login", { method: "POST" })).rejects.toMatchObject({
      code: "invalid_credentials",
    });
    expect(fetchMock).toHaveBeenCalledOnce();

    // Signed out in this tab: a 401 on an ordinary request is just the answer.
    await expect(apiClient("/api/v1/users/me")).rejects.toMatchObject({ status: 401 });
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });
});
