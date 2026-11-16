// @vitest-environment jsdom

import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ChatLink, isInternal } from "./chat-link";
import { WebSourcesProvider } from "./web-sources";

vi.mock("next/link", () => ({
  default: ({ href, children, ...props }: { href: string; children: React.ReactNode }) => (
    <a data-next-link="" href={href} {...props}>
      {children}
    </a>
  ),
}));

afterEach(cleanup);

describe("isInternal", () => {
  it("is a path of the app, not another site", () => {
    expect(isInternal("/c/123")).toBe(true);
    expect(isInternal("//evil.example/x")).toBe(false);
    expect(isInternal("/\\evil.example")).toBe(false);
    expect(isInternal("https://example.com")).toBe(false);
    expect(isInternal(undefined)).toBe(false);
  });
});

describe("ChatLink", () => {
  it("moves inside the app without leaving it", () => {
    render(<ChatLink href="/c/123">Cuộc trò chuyện</ChatLink>);
    const link = screen.getByText("Cuộc trò chuyện");
    expect(link.getAttribute("href")).toBe("/c/123");
    expect(link.hasAttribute("data-next-link")).toBe(true);
  });

  it("shows a page a web search returned as its citation chip", () => {
    render(
      <WebSourcesProvider
        sources={[
          {
            url: "https://vnexpress.net/a",
            title: "Bài báo",
            site: "vnexpress.net",
            snippet: "…",
            publishedDate: null,
          },
        ]}
      >
        <ChatLink href="https://vnexpress.net/a/">vnexpress.net</ChatLink>
      </WebSourcesProvider>,
    );
    expect(screen.getByRole("button", { name: "Nguồn: vnexpress.net" }).textContent).toContain(
      "vnexpress",
    );
  });
});
