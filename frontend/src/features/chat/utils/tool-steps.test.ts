import { describe, expect, it } from "vitest";
import type { WorkStep } from "./answer-blocks";
import { toolResultText, workDone } from "./tool-steps";

const tool = (id: string, name: string, result?: { content: string; error?: string }) =>
  ({
    kind: "tool",
    id,
    call: { id, type: "function", function: { name, arguments: "{}" } },
    result: result && { id: `r-${id}`, role: "tool", toolCallId: id, ...result },
  }) as WorkStep & { kind: "tool" };

describe("workDone", () => {
  it("says what the tools did, counted, in their order", () => {
    const steps: WorkStep[] = [
      { kind: "thinking", id: "t", text: "…" },
      tool("1", "get_current_time"),
      tool("2", "create_file"),
      tool("3", "create_file"),
      tool("4", "lookup_weather"),
    ];
    expect(workDone(steps)).toBe("xem giờ, tạo 2 tệp, lookup_weather");
    expect(workDone([tool("1", "search_web"), tool("2", "search_web"), tool("3", "read_web_page")])).toBe(
      "tìm trên web 2 lần, đọc trang web",
    );
    expect(workDone([{ kind: "thinking", id: "t", text: "…" }])).toBe("suy nghĩ");
  });

  it("counts only the files made; a tool that only failed was tried", () => {
    const failed = { content: "Could not store", error: "error" };
    expect(
      workDone([tool("1", "create_file", { content: "{}" }), tool("2", "create_file", failed)]),
    ).toBe("tạo 1 tệp");
    expect(workDone([tool("1", "create_file", failed)])).toBe("thử tạo tệp");
    expect(workDone([tool("1", "get_current_time", failed)])).toBe("thử xem giờ");
  });
});

describe("toolResultText", () => {
  it("reads a time, a made file, a short result and an error", () => {
    const clock = toolResultText(
      tool("1", "get_current_time", { content: "2026-11-03T02:40:23Z" }),
    );
    expect(clock?.text).toMatch(/2026/);

    const local = toolResultText(
      tool("1", "get_current_time", {
        content: JSON.stringify({ now: "2026-11-16T09:40:12+07:00", day_label: "Thứ Hai 16/11/2026" }),
      }),
    );
    expect(local).toEqual({ text: "09:40 · Thứ Hai 16/11/2026", isError: false });

    const skill = toolResultText(
      tool("1", "read_skill", {
        content: JSON.stringify({ name: "spreadsheet-report", title: "Lập bảng tính", files: [] }),
      }),
    );
    expect(skill?.text).toBe("Lập bảng tính");
    const reference = toolResultText(
      tool("1", "read_skill", {
        content: JSON.stringify({ title: "Lập bảng tính", file: "references/layout.md", content: "x" }),
      }),
    );
    expect(reference?.text).toBe("Lập bảng tính · references/layout.md");
    expect(workDone([tool("1", "read_skill", { content: "{}" })])).toBe("đọc hướng dẫn");

    const search = toolResultText(
      tool("1", "search_web", { content: JSON.stringify({ items: [], total: 9, shown: 8 }) }),
    );
    expect(search?.text).toBe("8 kết quả");
    const page = toolResultText(
      tool("1", "read_web_page", {
        content: JSON.stringify({ url: "https://www.python.org/about/", title: null, content: "x" }),
      }),
    );
    expect(page?.text).toBe("python.org");
    const file = toolResultText(
      tool("2", "create_file", {
        content: JSON.stringify({ file_id: "f", name: "báo cáo.xlsx", size_bytes: 2048 }),
      }),
    );
    expect(file).toEqual({ text: "báo cáo.xlsx · 2.0 KB", isError: false });
    expect(toolResultText(tool("3", "lookup", { content: "Hà Nội" }))?.text).toBe("Hà Nội");
    expect(toolResultText(tool("4", "lookup", { content: "x".repeat(200) }))).toBeNull();
    expect(
      toolResultText(tool("5", "create_file", { content: "", error: "Hết dung lượng" })),
    ).toEqual({
      text: "Hết dung lượng",
      isError: true,
    });
    expect(toolResultText(tool("6", "create_file"))).toBeNull();
    // ag-ui-langgraph's fixed flag: the message is the content.
    expect(
      toolResultText(
        tool("7", "create_file", { content: "Could not store the file", error: "error" }),
      ),
    ).toEqual({ text: "Could not store the file", isError: true });
  });
});
