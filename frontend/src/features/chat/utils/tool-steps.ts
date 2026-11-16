import type { WorkStep } from "./answer-blocks";
import { CREATE_FILE_TOOL, formatBytes, madeFile } from "./files";

type ToolStep = Extract<WorkStep, { kind: "tool" }>;

const CLOCK_TOOL = "get_current_time";
const SKILL_TOOL = "read_skill";
export const SEARCH_WEB_TOOL = "search_web";
export const READ_WEB_PAGE_TOOL = "read_web_page";

/** What a tool does, in the run's header ("tìm trên web, đọc trang web"). */
const DONE: Record<string, string> = {
  [SEARCH_WEB_TOOL]: "tìm trên web",
  [READ_WEB_PAGE_TOOL]: "đọc trang web",
};

/** "vnexpress.net" of a page's URL; null when it is not a URL. */
export function siteOf(url: string | null | undefined): string | null {
  if (!url) return null;
  try {
    return new URL(url).hostname.replace(/^www\./, "") || null;
  } catch {
    return null;
  }
}

/** A tool result's JSON object, or null when it is none. */
export function toolResultData(content: unknown): Record<string, unknown> | null {
  let value = content;
  if (typeof content === "string") {
    try {
      value = JSON.parse(content);
    } catch {
      return null;
    }
  }
  return value && typeof value === "object" && !Array.isArray(value)
    ? (value as Record<string, unknown>)
    : null;
}
/** Longest plain-text result shown as is on the step line. */
const SHORT_RESULT = 80;

/**
 * What a run did, in a few words, for its header: "xem giờ, tạo 2 tệp".
 * Only files actually made are counted (failed calls show as "bước lỗi");
 * a tool that only failed reads as tried ("thử tạo tệp").
 */
export function workDone(steps: readonly WorkStep[]): string {
  const counts = new Map<string, { done: number; failed: number }>();
  for (const step of steps) {
    if (step.kind !== "tool") continue;
    const count = counts.get(step.call.function.name) ?? { done: 0, failed: 0 };
    if (step.result?.error) count.failed += 1;
    else count.done += 1;
    counts.set(step.call.function.name, count);
  }
  if (counts.size === 0) return "suy nghĩ";
  return [...counts]
    .map(([name, { done, failed }]) => {
      if (name === CREATE_FILE_TOOL) return done > 0 ? `tạo ${done} tệp` : "thử tạo tệp";
      if (done === 0 && failed > 0) {
        if (name === CLOCK_TOOL) return "thử xem giờ";
        if (name === SKILL_TOOL) return "thử đọc hướng dẫn";
        if (DONE[name]) return `thử ${DONE[name]}`;
        return `thử ${name}`;
      }
      if (name === CLOCK_TOOL) return done > 1 ? `xem giờ ${done} lần` : "xem giờ";
      if (name === SKILL_TOOL) return "đọc hướng dẫn";
      if (DONE[name]) return done > 1 ? `${DONE[name]} ${done} lần` : DONE[name];
      return done > 1 ? `${name} ×${done}` : name;
    })
    .join(", ");
}

/**
 * A failed tool's message. ag-ui-langgraph can only flag LangChain's error
 * status with the fixed text "error"; the tool's own words are the content.
 */
export function toolErrorText(error: string, content: string): string {
  return error === "error" ? content || "Công cụ báo lỗi" : error;
}

/**
 * A tool's result in words for its step line ("09:40 3/11/2026",
 * "báo cáo.xlsx · 4.9 KB"), or its error; null when it has none or the
 * result is too long to read in a line (it stays in the technical details).
 */
export function toolResultText(step: ToolStep): { text: string; isError: boolean } | null {
  const result = step.result;
  if (!result) return null;
  const content = typeof result.content === "string" ? result.content.trim() : "";
  if (result.error) return { text: toolErrorText(result.error, content), isError: true };
  const name = step.call.function.name;
  if (name === CLOCK_TOOL) {
    const clock = clockText(content);
    if (clock) return { text: clock, isError: false };
    // Answers saved before S15 hold a bare UTC timestamp.
    const time = new Date(content);
    if (!Number.isNaN(time.getTime())) {
      return {
        text: time.toLocaleString("vi-VN", {
          hour: "2-digit",
          minute: "2-digit",
          day: "numeric",
          month: "numeric",
          year: "numeric",
        }),
        isError: false,
      };
    }
  }
  if (name === SKILL_TOOL) {
    const skill = skillText(content);
    if (skill) return { text: skill, isError: false };
  }
  const data = name === SEARCH_WEB_TOOL || name === READ_WEB_PAGE_TOOL ? toolResultData(content) : null;
  if (data && name === SEARCH_WEB_TOOL) {
    const shown = typeof data.shown === "number" ? data.shown : 0;
    return { text: shown > 0 ? `${shown} kết quả` : "Không có kết quả", isError: false };
  }
  if (data && name === READ_WEB_PAGE_TOOL) {
    // A page by its title, or its site when it has none.
    const title = typeof data.title === "string" && data.title ? data.title : null;
    const text = title ?? siteOf(typeof data.url === "string" ? data.url : null);
    if (text) return { text, isError: false };
  }
  const made = madeFile(name, content);
  if (made) return { text: `${made.name} · ${formatBytes(made.sizeBytes)}`, isError: false };
  if (content && content.length <= SHORT_RESULT && !content.includes("\n")) {
    return { text: content, isError: false };
  }
  return null;
}

/**
 * `{now, day_label}` of `get_current_time` as "09:40 · Thứ Hai 16/11/2026",
 * in the server's time zone (the offset `now` carries), not the browser's.
 */
function clockText(content: string): string | null {
  let parsed: unknown;
  try {
    parsed = JSON.parse(content);
  } catch {
    return null;
  }
  if (typeof parsed !== "object" || parsed === null) return null;
  const { now, day_label: day } = parsed as { now?: unknown; day_label?: unknown };
  if (typeof now !== "string" || typeof day !== "string") return null;
  const time = /T(\d{2}:\d{2})/.exec(now)?.[1];
  return time ? `${time} · ${day}` : day;
}

/** `read_skill`'s result: the guide's title, and the file read when it was one. */
function skillText(content: string): string | null {
  let parsed: unknown;
  try {
    parsed = JSON.parse(content);
  } catch {
    return null;
  }
  if (typeof parsed !== "object" || parsed === null) return null;
  const { title, file } = parsed as { title?: unknown; file?: unknown };
  if (typeof title !== "string") return null;
  return typeof file === "string" ? `${title} · ${file}` : title;
}
