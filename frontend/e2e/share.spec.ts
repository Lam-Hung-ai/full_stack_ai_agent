import { expect, test } from "@playwright/test";

const TITLE = "Kế hoạch ra mắt sản phẩm";
const ANSWER = "Tuần một: chuẩn bị tài liệu";

test.describe("a shared conversation", () => {
  test("a public link has its content in the first HTML", async ({ request }) => {
    // No browser, no JavaScript: only what the server sends.
    const html = await (await request.get("/s/public-link")).text();

    expect(html).toContain(`<title>${TITLE} · Agent Chat</title>`);
    expect(html).toContain(ANSWER);
    // The token is the secret of the link.
    expect(html).toContain('<meta name="robots" content="noindex, nofollow"');
    expect(html).toContain('<meta name="referrer" content="no-referrer"');
  });

  test("a link for members only shows no content to a visitor", async ({ request }) => {
    const html = await (await request.get("/s/members-only")).text();

    expect(html).toContain("<title>Cuộc trò chuyện được chia sẻ · Agent Chat</title>");
    expect(html).not.toContain(TITLE);
    expect(html).not.toContain(ANSWER);
  });

  test("the browser shows the conversation without waiting for a session", async ({ page }) => {
    await page.goto("/s/public-link");

    await expect(page.getByRole("heading", { name: TITLE })).toBeVisible();
    await expect(page.getByText(ANSWER)).toBeVisible();
    await expect(page.getByRole("link", { name: "Đăng nhập để hỏi tiếp" })).toBeVisible();
  });
});
