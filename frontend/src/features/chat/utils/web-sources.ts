import type { AnswerBlock } from "./answer-blocks";
import { READ_WEB_PAGE_TOOL, SEARCH_WEB_TOOL, siteOf, toolResultData } from "./tool-steps";

/** A web page the agent found or read (S18), as the answer cites it. */
export type WebSource = {
  url: string;
  title: string;
  site: string;
  snippet: string;
  publishedDate: string | null;
};

/** Longest excerpt of a page read whole that a citation shows. */
const EXCERPT = 300;

/**
 * What a link and a page are matched by: the URL without its fragment or a
 * trailing slash, so `https://a.vn/x/` cites `https://a.vn/x`. Null for
 * anything but an http(s) URL.
 */
export function sourceKey(url: string | undefined): string | null {
  if (!url) return null;
  try {
    const parsed = new URL(url);
    if (parsed.protocol !== "http:" && parsed.protocol !== "https:") return null;
    parsed.hash = "";
    return parsed.href.replace(/\/$/, "");
  } catch {
    return null;
  }
}

function text(value: unknown): string {
  return typeof value === "string" ? value.trim() : "";
}

/** "2026-10-30" of an ISO date or time; null for anything else. */
function isoDate(value: unknown): string | null {
  const date = text(value).slice(0, 10);
  return /^\d{4}-\d{2}-\d{2}$/.test(date) ? date : null;
}

function sourceOf(row: Record<string, unknown>, snippet: string): WebSource | null {
  const url = text(row.url);
  if (!sourceKey(url)) return null;
  const site = siteOf(url) ?? url;
  return {
    url,
    title: text(row.title) || site,
    site,
    snippet,
    publishedDate: isoDate(row.published),
  };
}

/** A tool result's pages: a search's results, or the one page read. */
function pagesOf(name: string, data: Record<string, unknown>): WebSource[] {
  if (name === SEARCH_WEB_TOOL) {
    const items = Array.isArray(data.items) ? data.items : [];
    return items.flatMap((item) => {
      if (!item || typeof item !== "object") return [];
      const row = item as Record<string, unknown>;
      const source = sourceOf(row, plainExcerpt(text(row.snippet)));
      return source ? [source] : [];
    });
  }
  const content = plainExcerpt(text(data.content));
  const excerpt = content.length > EXCERPT ? `${content.slice(0, EXCERPT).trimEnd()}…` : content;
  const source = sourceOf(data, excerpt);
  return source ? [source] : [];
}

/**
 * The pages this answer's web tools returned (results of `search_web`, pages
 * `read_web_page` read), first seen first and each once; a page read whole
 * keeps the excerpt of its search result. What the answer may cite and what
 * its "Tham khảo" list shows.
 */
export function webSources(blocks: readonly AnswerBlock[]): WebSource[] {
  const seen = new Map<string, WebSource>();
  for (const block of blocks) {
    if (block.kind !== "work") continue;
    for (const step of block.steps) {
      if (step.kind !== "tool" || !step.result || step.result.error) continue;
      const name = step.call.function.name;
      if (name !== SEARCH_WEB_TOOL && name !== READ_WEB_PAGE_TOOL) continue;
      const data = toolResultData(step.result.content);
      if (!data) continue;
      for (const source of pagesOf(name, data)) {
        const key = sourceKey(source.url);
        if (key && !seen.has(key)) seen.set(key, source);
      }
    }
  }
  return [...seen.values()];
}

/** Endings of a domain that name no site: "vnexpress.net", "moit.gov.vn". */
const DOMAIN_ENDINGS = new Set(["com", "net", "org", "vn", "gov", "edu", "co", "io", "info", "biz", "asia"]);

/**
 * A site's short name for its citation chip, like ChatGPT's: "vnexpress" for
 * vnexpress.net, "linkedin" for vn.linkedin.com, "moit" for moit.gov.vn.
 */
export function siteLabel(site: string): string {
  const labels = site.toLowerCase().split(".").filter(Boolean);
  while (labels.length > 1 && DOMAIN_ENDINGS.has(labels[labels.length - 1] ?? "")) labels.pop();
  return labels[labels.length - 1] ?? site;
}

/**
 * Where a site's icon may be, in the order to try: the site's own
 * `/favicon.ico`, then DuckDuckGo's icon service, which finds icons a site
 * only declares in its HTML (TopCV, ITviec, CafeF) and follows `linkedin.com`
 * to `www.linkedin.com`. The service is told the host name only, never the
 * page, and the image is loaded without a referrer; Google's service would
 * also work but tracks. A site with neither shows a globe (`SiteIcon`).
 */
export function faviconUrls(url: string): string[] {
  try {
    const { origin, protocol, hostname } = new URL(url);
    if (protocol !== "http:" && protocol !== "https:") return [];
    return [`${origin}/favicon.ico`, `https://icons.duckduckgo.com/ip3/${hostname}.ico`];
  } catch {
    return [];
  }
}

/**
 * A page's text as plain words for an excerpt: what `read_web_page` returns
 * is markdown ("# Tên", "**đậm**", "[chữ](url)"), which would show raw.
 */
export function plainExcerpt(markdown: string): string {
  return markdown
    .replace(/!\[[^\]]*\]\([^)]*\)/g, " ")
    .replace(/\[([^\]]*)\]\([^)]*\)/g, "$1")
    .replace(/<[^>]+>/g, " ")
    .replace(/^\s{0,3}(#{1,6}|>|[-*+]|\d+\.)\s+/gm, "")
    .replace(/(^|\s)#{1,6}\s+/g, "$1")
    .replace(/(\*\*|__|\*|_|~~|`)(\S(?:.*?\S)?)\1/g, "$2")
    .replace(/\|/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}
