import { expect, test, type Page } from "@playwright/test";

/**
 * The cookie session, as a browser sees it (G4 of
 * docs/frontend-session-cookie-plan.md). The backend is `e2e/mock-backend.mjs`,
 * which follows the contract tested against the real one in
 * `backend/tests/api/auth/test_cookie_session.py`. The chat's streaming needs
 * the real stack and is not covered here.
 */
const MOCK = "http://127.0.0.1:4010";

// All these tests share one mock backend: they run one after the other.
test.describe.configure({ mode: "serial" });

test.beforeEach(async ({ request }) => {
  await request.post(`${MOCK}/__test/reset`);
});

async function signIn(page: Page) {
  await page.goto("/login");
  await page.getByLabel("Email").fill("an@example.com");
  await page.getByLabel("Mật khẩu").fill("Str0ng!pass");
  await page.getByRole("button", { name: "Đăng nhập" }).click();
  await expect(page.getByRole("navigation", { name: "Cuộc trò chuyện" })).toBeVisible();
}

async function mockState(page: Page) {
  return (await page.request.get(`${MOCK}/__test/state`)).json();
}

test("signing in keeps the token in cookies and out of everything the page can read", async ({
  page,
  context,
}) => {
  const bodies: string[] = [];
  page.on("response", async (response) => {
    if (response.url().includes("/api/v1/")) bodies.push(await response.text().catch(() => ""));
  });

  await signIn(page);

  const cookies = await context.cookies();
  const access = cookies.find((cookie) => cookie.name === "access_token");
  const refresh = cookies.find((cookie) => cookie.name === "refresh_token");
  expect(access).toMatchObject({ httpOnly: true, sameSite: "Lax", path: "/" });
  expect(refresh).toMatchObject({ httpOnly: true, sameSite: "Strict", path: "/api/v1/auth" });

  const secrets = [access!.value, refresh!.value];
  const readable = await page.evaluate(
    (values) => {
      const where = {
        cookie: document.cookie,
        localStorage: JSON.stringify({ ...localStorage }),
        sessionStorage: JSON.stringify({ ...sessionStorage }),
        html: document.documentElement.outerHTML,
      };
      return Object.entries(where)
        .filter(([, text]) => values.some((value) => text.includes(value)))
        .map(([name]) => name);
    },
    secrets,
  );
  expect(readable).toEqual([]);
  // Nor did any API answer carry a token in its JSON (and there were answers to check).
  expect(bodies.length).toBeGreaterThan(0);
  expect(bodies.filter((body) => secrets.some((secret) => body.includes(secret)))).toEqual([]);
});

test("reloading a signed-in page does not pass through the login page", async ({ page }) => {
  await signIn(page);
  const visited: string[] = [];
  page.on("framenavigated", (frame) => visited.push(frame.url()));

  await page.reload();

  await expect(page.getByRole("navigation", { name: "Cuộc trò chuyện" })).toBeVisible();
  expect(visited.filter((url) => url.includes("/login"))).toEqual([]);
  expect(new URL(page.url()).pathname).toBe("/");
});

test("an access token that ran out is renewed without the user noticing", async ({ page }) => {
  await signIn(page);
  expect((await mockState(page)).refreshCalls).toBe(0);
  // The access token runs out; the refresh cookie is still good.
  await page.request.post(`${MOCK}/__test/expire`);

  await page.getByRole("button", { name: "Tìm kiếm" }).click();
  await page.getByPlaceholder("Tìm kiếm cuộc trò chuyện…").fill("kế hoạch");

  // The search was refused once, the session was renewed once, and it was asked again.
  await expect
    .poll(async () => (await mockState(page)).searchCalls)
    .toBe(1);
  expect((await mockState(page)).refreshCalls).toBe(1);
  expect(new URL(page.url()).pathname).toBe("/");
});

test("signing out ends the session and the next visit goes to the login page", async ({
  page,
  context,
}) => {
  await signIn(page);

  await page.getByRole("button", { name: /An/ }).click();
  await page.getByRole("menuitem", { name: "Đăng xuất" }).click();

  await expect(page).toHaveURL(/\/login/);
  const names = (await context.cookies()).map((cookie) => cookie.name);
  expect(names).not.toContain("access_token");
  expect(names).not.toContain("refresh_token");

  await page.goto("/c/abc");
  await expect(page).toHaveURL(/\/login\?next=%2Fc%2Fabc$/);
});

test("a visitor with no session is sent to the login page before the app loads", async ({
  page,
}) => {
  const requests: string[] = [];
  page.on("request", (request) => requests.push(request.url()));

  await page.goto("/");
  await expect(page).toHaveURL(/\/login$/);
  await page.goto("/c/abc?tab=1");
  await expect(page).toHaveURL(/\/login\?next=%2Fc%2Fabc%3Ftab%3D1$/);

  // It never asked the API for a session it could not have.
  expect(requests.filter((url) => url.includes("/api/v1/auth/session"))).toEqual([]);
});

// --- what the server renders for a signed-in visitor (G5) -------------------------

/** Sign in through the API, as a page does, so this request context holds the cookies. */
async function apiSignIn(request: import("@playwright/test").APIRequestContext) {
  const response = await request.post("/api/v1/auth/login", {
    data: { email: "an@example.com", password: "Str0ng!pass", remember: false },
    headers: { Origin: "http://localhost:3100", "X-Session-Mode": "cookie" },
  });
  expect(response.status()).toBe(200);
}

test("the first HTML of the app already has the signed-in user and the app shell", async ({
  request,
}) => {
  await apiSignIn(request);

  const html = await (await request.get("/")).text();

  // The user's name is in the user menu: the shell rendered, not a spinner.
  expect(html).toContain("An</span>");
  expect(html).toContain("Cuộc trò chuyện");
});

test("a signed-in reload opens the session on the server, not with a call from the page", async ({
  page,
}) => {
  await signIn(page);
  const before = (await mockState(page)).sessionCalls;

  await page.reload();
  await expect(page.getByRole("navigation", { name: "Cuộc trò chuyện" })).toBeVisible();

  expect((await mockState(page)).sessionCalls).toBe(before);
});

test("a conversation arrives in the first HTML with its messages", async ({ request }) => {
  await apiSignIn(request);

  const html = await (await request.get("/c/abc")).text();
  expect(html).toContain("Gửi báo cáo cho khách hàng");

  // The browser did not ask again for what the server had already read.
  const state = await (await request.get(`${MOCK}/__test/state`)).json();
  expect(state.conversationCalls).toBe(1);
  expect(state.historyCalls).toBe(1);
});

test("an access token that ran out still gives a working page, opened in the browser", async ({
  page,
}) => {
  await signIn(page);
  await page.request.post(`${MOCK}/__test/expire`);

  await page.reload();

  // The server found nothing to seed; the browser renewed the session and the app opened.
  await expect(page.getByRole("navigation", { name: "Cuộc trò chuyện" })).toBeVisible();
  expect(new URL(page.url()).pathname).toBe("/");
  expect((await mockState(page)).refreshCalls + (await mockState(page)).sessionCalls).toBeGreaterThan(0);
});
