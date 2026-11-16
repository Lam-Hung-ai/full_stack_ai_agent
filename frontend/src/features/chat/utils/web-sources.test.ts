import type { ToolCall } from "@ag-ui/client";
import { describe, expect, it } from "vitest";
import type { AnswerBlock, WorkStep } from "./answer-blocks";
import { faviconUrls, plainExcerpt, siteLabel, sourceKey, webSources } from "./web-sources";

function step(id: string, name: string, result: unknown, error?: string): WorkStep {
  const call: ToolCall = { id, type: "function", function: { name, arguments: "{}" } };
  return {
    kind: "tool",
    id,
    call,
    result: {
      id: `${id}:result`,
      role: "tool",
      toolCallId: id,
      content: typeof result === "string" ? result : JSON.stringify(result),
      ...(error ? { error } : {}),
    },
  };
}

function hit(url: string, published: string | null = null) {
  return { title: "Trang", url, snippet: "Trích đoạn", source: "", published };
}

function work(id: string, steps: WorkStep[]): AnswerBlock {
  return { kind: "work", id, steps };
}

describe("webSources", () => {
  it("lists every page the answer's searches returned, each once, first seen first", () => {
    const blocks: AnswerBlock[] = [
      work("w1", [
        step("a", "search_web", {
          items: [hit("https://www.a.vn/x/", "2026-10-30T00:00:00"), hit("https://b.vn/y")],
        }),
      ]),
      { kind: "text", id: "t1", text: "…" },
      work("w2", [step("b", "search_web", { items: [hit("https://www.a.vn/x#tom-tat")] })]),
    ];
    expect(webSources(blocks)).toEqual([
      {
        url: "https://www.a.vn/x/",
        title: "Trang",
        site: "a.vn",
        snippet: "Trích đoạn",
        publishedDate: "2026-10-30",
      },
      { url: "https://b.vn/y", title: "Trang", site: "b.vn", snippet: "Trích đoạn", publishedDate: null },
    ]);
  });

  it("adds a page read whole, with the start of its text, unless a search found it", () => {
    const read = step("r", "read_web_page", {
      url: "https://c.vn/luat",
      title: null,
      content: `Điều 25.\n\nThời gian thử việc ${"dài ".repeat(200)}`,
      truncated: false,
    });
    const again = step("r2", "read_web_page", { url: "https://b.vn/y", title: "B", content: "…" });
    const sources = webSources([
      work("w1", [step("a", "search_web", { items: [hit("https://b.vn/y")] }), read, again]),
    ]);
    expect(sources.map((source) => source.url)).toEqual(["https://b.vn/y", "https://c.vn/luat"]);
    expect(sources[0].snippet).toBe("Trích đoạn");
    expect(sources[1]).toMatchObject({ title: "c.vn", site: "c.vn" });
    expect(sources[1].snippet.startsWith("Điều 25. Thời gian thử việc")).toBe(true);
    expect(sources[1].snippet.endsWith("…")).toBe(true);
  });

  it("skips failed calls, other tools and links that are not web pages", () => {
    const blocks: AnswerBlock[] = [
      work("w1", [
        step("a", "search_web", "Không tìm kiếm được trên web lúc này", "error"),
        step("b", "read_web_page", "Không đọc được trang này", "error"),
        step("c", "search_candidates", { items: [hit("https://c.vn")] }),
        step("d", "search_web", { items: [hit("javascript:alert(1)"), hit("/dashboard/x"), { url: 3 }] }),
      ]),
    ];
    expect(webSources(blocks)).toEqual([]);
  });
});

describe("sourceKey", () => {
  it("matches a link to its page without the fragment or a trailing slash", () => {
    expect(sourceKey("https://a.vn/x/#p2")).toBe(sourceKey("https://a.vn/x"));
    expect(sourceKey("mailto:a@b.vn")).toBeNull();
    expect(sourceKey(undefined)).toBeNull();
  });
});

describe("siteLabel", () => {
  it.each([
    ["vnexpress.net", "vnexpress"],
    ["vn.linkedin.com", "linkedin"],
    ["moit.gov.vn", "moit"],
    ["thuvienphapluat.vn", "thuvienphapluat"],
    ["viblo.asia", "viblo"],
    ["github.com", "github"],
    ["localhost", "localhost"],
  ])("%s → %s", (site, label) => {
    expect(siteLabel(site)).toBe(label);
  });
});

describe("faviconUrls", () => {
  it("asks the cited site first, then the icon service with the host name only", () => {
    expect(faviconUrls("https://www.topcv.vn/viec-lam/ke-toan?x=1#top")).toEqual([
      "https://www.topcv.vn/favicon.ico",
      "https://icons.duckduckgo.com/ip3/www.topcv.vn.ico",
    ]);
  });

  it("has none for what is not a web page", () => {
    expect(faviconUrls("javascript:alert(1)")).toEqual([]);
    expect(faviconUrls("không phải url")).toEqual([]);
  });
});

describe("plainExcerpt", () => {
  it("drops the markdown a page read whole comes in", () => {
    expect(
      plainExcerpt(
        "# Thong Truong Minh\nDa Nang City\n## About\n**AI Engineer** with [LangGraph](https://x.dev) ![logo](a.png)\n- Python | FastAPI",
      ),
    ).toBe("Thong Truong Minh Da Nang City About AI Engineer with LangGraph Python FastAPI");
  });

  it("keeps a hash or star that is part of the text", () => {
    expect(plainExcerpt("C# và 5*3 lập trình viên")).toBe("C# và 5*3 lập trình viên");
  });
});
