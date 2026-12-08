import { expect, test } from "@playwright/test";

test("the login page renders its form", async ({ page }) => {
  await page.goto("/login");

  await expect(page).toHaveTitle("Đăng nhập · Agent Chat");
  await expect(page.getByText("Đăng nhập").first()).toBeVisible();
  await expect(page.getByLabel("Email")).toBeVisible();
  await expect(page.getByLabel("Mật khẩu")).toBeVisible();
});

test("a visitor with no session is sent to the login page", async ({ page }) => {
  // No backend runs in this test: it has no session.
  await page.route("**/api/v1/auth/session", (route) =>
    route.fulfill({
      status: 401,
      contentType: "application/json",
      body: JSON.stringify({ error: { code: "invalid_refresh_token" } }),
    }),
  );

  await page.goto("/");

  await expect(page).toHaveURL(/\/login/);
});

test("every page carries the security headers", async ({ request }) => {
  for (const path of ["/login", "/s/public-link"]) {
    const headers = (await request.get(path)).headers();

    expect(headers["x-content-type-options"], path).toBe("nosniff");
    expect(headers["x-frame-options"], path).toBe("DENY");
    expect(headers["content-security-policy"], path).toContain("frame-ancestors 'none'");
    expect(headers["content-security-policy"], path).toContain("object-src 'none'");
    expect(headers["referrer-policy"], path).toBe("strict-origin-when-cross-origin");
    expect(headers["permissions-policy"], path).toContain("microphone=()");
  }
});
