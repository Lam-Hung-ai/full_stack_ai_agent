import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { HttpResponse, http } from "msw";
import { server, setupMsw } from "@/test/msw";

setupMsw();

const API = "http://api.test";

beforeEach(() => {
  vi.stubEnv("NEXT_PUBLIC_API_URL", API);
  vi.resetModules();
});

afterEach(() => {
  vi.unstubAllEnvs();
});

async function load() {
  const session = await import("@/lib/auth/session");
  const client = await import("./client");
  return { ...session, ...client };
}

describe("apiClient over real HTTP", () => {
  it("shares one refresh between concurrent 401s and replays each request once", async () => {
    const { apiClient, markSignedIn } = await load();
    markSignedIn();
    let refreshes = 0;
    let fresh = false;
    const seen: string[] = [];
    server.use(
      http.post(`${API}/api/v1/auth/refresh`, async ({ request }) => {
        refreshes += 1;
        expect(request.headers.get("X-Session-Mode")).toBe("cookie");
        // Slow enough that the second 401 arrives while the first refresh runs.
        await new Promise((resolve) => setTimeout(resolve, 30));
        fresh = true; // the new access cookie the browser now holds
        return HttpResponse.json({ access_token: null, expires_in: 900 });
      }),
      http.get(`${API}/api/v1/things/:id`, ({ request, params }) => {
        seen.push(`${params.id}:${request.headers.get("X-Session-Mode")}`);
        if (!fresh) {
          return HttpResponse.json({ error: { code: "invalid_access_token" } }, { status: 401 });
        }
        return HttpResponse.json({ id: params.id });
      }),
    );

    const [a, b] = await Promise.all([
      apiClient<{ id: string }>("/api/v1/things/a"),
      apiClient<{ id: string }>("/api/v1/things/b"),
    ]);

    expect([a.id, b.id]).toEqual(["a", "b"]);
    expect(refreshes).toBe(1);
    // Each request went twice, the second time with a fresh session, always as a page.
    expect(seen.sort()).toEqual(["a:cookie", "a:cookie", "b:cookie", "b:cookie"]);
  });

  it("turns an error body into an ApiError with the backend's code", async () => {
    const { apiClient } = await load();
    const { ApiError } = await import("./api-error");
    server.use(
      http.post(`${API}/api/v1/folders`, () =>
        HttpResponse.json({ error: { code: "folder_name_taken" } }, { status: 409 }),
      ),
    );

    const failure = await apiClient("/api/v1/folders", { method: "POST", body: { name: "x" } }).catch(
      (error: unknown) => error,
    );

    expect(failure).toBeInstanceOf(ApiError);
    expect(failure).toMatchObject({ status: 409, code: "folder_name_taken" });
  });
});
