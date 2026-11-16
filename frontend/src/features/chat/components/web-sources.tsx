"use client";

import { createContext, type ReactNode, useContext, useMemo, useState } from "react";
import { ArrowUpRightIcon, ChevronLeftIcon, ChevronRightIcon, GlobeIcon } from "lucide-react";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import {
  Trace,
  TraceCollapsible,
  TraceCollapsibleContent,
  TraceCollapsibleTrigger,
  TraceDescription,
  TraceIcon,
  TraceLine,
  TraceTitle,
} from "@/components/ui/trace";
import { cn } from "@/lib/utils";
import { faviconUrls, siteLabel, sourceKey, type WebSource } from "../utils/web-sources";

const DATE = new Intl.DateTimeFormat("vi-VN", { day: "2-digit", month: "2-digit", year: "numeric" });

/** "30/10/2026" of an ISO date ("2026-10-30"); the date as given if unreadable. */
function formatDate(value: string): string {
  const [year, month, day] = value.split("-").map(Number);
  if (!year || !month || !day) return value;
  return DATE.format(new Date(year, month - 1, day));
}

const NEW_TAB = " (mở trong tab mới)";

const WebSourcesContext = createContext<ReadonlyMap<string, WebSource>>(new Map());

/** The pages an answer may cite, for the links inside it (`ChatLink`). */
export function WebSourcesProvider({
  sources,
  children,
}: {
  sources: readonly WebSource[];
  children: ReactNode;
}) {
  const byKey = useMemo(
    () => new Map(sources.map((source) => [sourceKey(source.url) ?? source.url, source])),
    [sources],
  );
  return <WebSourcesContext value={byKey}>{children}</WebSourcesContext>;
}

/** The pages several links point to, each when a web search returned it. */
export function useWebSources(hrefs: readonly string[]): (WebSource | undefined)[] {
  const sources = useContext(WebSourcesContext);
  return hrefs.map((href) => {
    const key = sourceKey(href);
    return key ? sources.get(key) : undefined;
  });
}

/**
 * A site's favicon, tried where `faviconUrls` says in turn, a globe when none
 * loads. Decorative: the site's name is always written beside it.
 */
export function SiteIcon({ url, className }: { url: string; className?: string }) {
  const candidates = faviconUrls(url);
  const [tried, setTried] = useState(0);
  const src = candidates[tried];
  if (!src) {
    return <GlobeIcon aria-hidden className={cn("shrink-0 text-muted-foreground", className)} />;
  }
  return (
    // eslint-disable-next-line @next/next/no-img-element -- another site's icon, not optimisable
    <img
      alt=""
      className={cn("shrink-0 rounded-[3px] object-contain", className)}
      decoding="async"
      key={src}
      onError={() => setTried(tried + 1)}
      referrerPolicy="no-referrer"
      src={src}
    />
  );
}

/**
 * The sources cited together at one place in the answer (ai-elements Inline
 * Citation, after ChatGPT): a chip with the first site's icon and short name,
 * "+1" when more follow; a click opens a card with the page's title, excerpt
 * and date, paging through the sources with ‹ ›. The title opens the page.
 */
export function WebCitation({ sources }: { sources: readonly WebSource[] }) {
  const [index, setIndex] = useState(0);
  const first = sources[0];
  if (!first) return null;
  const current = sources[Math.min(index, sources.length - 1)] ?? first;
  const more = sources.length - 1;
  const label = `Nguồn: ${sources.map((source) => source.site).join(", ")}`;

  return (
    <Popover onOpenChange={(open) => open && setIndex(0)}>
      <PopoverTrigger asChild>
        <button
          aria-label={label}
          className="mx-0.5 inline-flex h-5 max-w-44 translate-y-[-1px] items-center gap-1 rounded-full bg-muted py-0 pr-2 pl-1 align-middle font-normal font-sans text-[11px] text-muted-foreground leading-none transition-colors hover:bg-accent hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring data-[state=open]:bg-accent data-[state=open]:text-foreground"
          type="button"
        >
          <SiteIcon className="size-3.5" url={first.url} />
          <span className="truncate">{siteLabel(first.site)}</span>
          {more > 0 && <span className="shrink-0 tabular-nums opacity-80">+{more}</span>}
        </button>
      </PopoverTrigger>
      <PopoverContent align="start" className="w-80 max-w-[calc(100vw-1.5rem)] p-0 font-sans" collisionPadding={12}>
        {sources.length > 1 && (
          <div className="flex items-center justify-between border-border/60 border-b px-2 py-1.5">
            <div className="flex items-center gap-0.5 text-muted-foreground text-xs tabular-nums">
              <PagerButton
                disabled={index === 0}
                label="Nguồn trước"
                onClick={() => setIndex(index - 1)}
              >
                <ChevronLeftIcon />
              </PagerButton>
              <span aria-live="polite" className="min-w-8 text-center">
                {index + 1}/{sources.length}
              </span>
              <PagerButton
                disabled={index === sources.length - 1}
                label="Nguồn sau"
                onClick={() => setIndex(index + 1)}
              >
                <ChevronRightIcon />
              </PagerButton>
            </div>
            <div className="flex items-center gap-1.5 text-muted-foreground text-xs">
              <span className="-space-x-1 flex">
                {sources.slice(0, 3).map((source) => (
                  <span
                    className="flex size-4 items-center justify-center rounded-full bg-background ring-2 ring-popover"
                    key={source.url}
                  >
                    <SiteIcon className="size-3" url={source.url} />
                  </span>
                ))}
              </span>
              {sources.length} nguồn
            </div>
          </div>
        )}
        <a
          className="group block rounded-lg p-3 outline-none hover:bg-accent/50 focus-visible:bg-accent/50"
          href={current.url}
          rel="noreferrer"
          target="_blank"
        >
          <span className="flex items-center gap-1.5 text-muted-foreground text-xs">
            {/* Keyed: paging to another source starts its icon afresh. */}
            <SiteIcon className="size-3.5" key={current.url} url={current.url} />
            <span className="truncate">{current.site}</span>
            {current.publishedDate && (
              <span className="shrink-0">· {formatDate(current.publishedDate)}</span>
            )}
          </span>
          <span className="mt-1.5 line-clamp-2 font-semibold leading-snug group-hover:underline">
            {current.title}
            <span className="sr-only">{NEW_TAB}</span>
          </span>
          {current.snippet && (
            <span className="mt-1 line-clamp-3 text-muted-foreground text-xs leading-relaxed">
              {current.snippet}
            </span>
          )}
        </a>
      </PopoverContent>
    </Popover>
  );
}

function PagerButton({
  label,
  disabled,
  onClick,
  children,
}: {
  label: string;
  disabled: boolean;
  onClick: () => void;
  children: ReactNode;
}) {
  return (
    <button
      aria-label={label}
      className="flex size-6 items-center justify-center rounded-md hover:bg-accent hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:pointer-events-none disabled:opacity-40 [&_svg]:size-3.5"
      disabled={disabled}
      onClick={onClick}
      type="button"
    >
      {children}
    </button>
  );
}

/**
 * The pages the agent read for this answer (ai-elements Sources), folded
 * under "Tham khảo N nguồn" below the answer; each opens in a new tab.
 */
export function WebSources({ sources }: { sources: readonly WebSource[] }) {
  if (sources.length === 0) return null;
  return (
    <TraceCollapsible>
      <TraceCollapsibleTrigger>
        <TraceLine>
          <TraceIcon>
            <GlobeIcon />
          </TraceIcon>
          <TraceTitle>Tham khảo {sources.length} nguồn</TraceTitle>
        </TraceLine>
      </TraceCollapsibleTrigger>
      <TraceCollapsibleContent className="border-dashed">
        <Trace>
          {sources.map((source) => (
            <a href={source.url} key={source.url} rel="noreferrer" target="_blank">
              <TraceLine>
                <TraceIcon>
                  <SiteIcon className="size-3.5" url={source.url} />
                </TraceIcon>
                <TraceTitle>
                  {source.title}
                  <span className="sr-only">{NEW_TAB}</span>
                </TraceTitle>
                <TraceDescription className="min-w-0 shrink truncate">
                  · {source.site}
                </TraceDescription>
                <TraceIcon>
                  <ArrowUpRightIcon />
                </TraceIcon>
              </TraceLine>
            </a>
          ))}
        </Trace>
      </TraceCollapsibleContent>
    </TraceCollapsible>
  );
}
