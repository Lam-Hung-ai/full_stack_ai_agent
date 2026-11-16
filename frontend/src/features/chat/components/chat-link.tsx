"use client";

import { type ComponentProps, Fragment } from "react";
import Link from "next/link";
import { type Components, defaultComponents, type ExtraProps } from "streamdown";
import { cn } from "@/lib/utils";
import { CITATION_GROUP } from "../utils/citation-groups";
import { siteOf } from "../utils/tool-steps";
import type { WebSource } from "../utils/web-sources";
import { useWebSources, WebCitation } from "./web-sources";

type ChatLinkProps = ComponentProps<"a"> & ExtraProps;

/** A path inside the app ("/c/…"); "//host" is another site. */
export function isInternal(href: string | undefined): href is string {
  return !!href && href.startsWith("/") && !href.startsWith("//") && !href.startsWith("/\\");
}

/**
 * A link in the agent's answer. A link to a page a web search returned is its
 * citation chip (S18); a path inside the app moves there without a reload;
 * other links keep streamdown's own behavior (it asks before leaving).
 */
export function ChatLink(props: ChatLinkProps) {
  const { href, children, className } = props;
  // Citations written one after another come merged (`citation-groups.ts`).
  const group = (props as Record<string, unknown>)[CITATION_GROUP];
  const hrefs = typeof group === "string" ? group.split(" ") : href ? [href] : [];
  const sources = useWebSources(hrefs);

  if (sources.some(Boolean)) {
    // Only pages a web search returned are cited; another link in the run
    // stays a plain link after the chip.
    const cited = sources.filter((source): source is WebSource => !!source);
    const others = hrefs.filter((_, index) => !sources[index]);
    return (
      <>
        <WebCitation sources={cited} />
        {others.map((other) => (
          <Fragment key={other}>
            {" "}
            <ExternalLink {...props} href={other}>
              {siteOf(other) ?? other}
            </ExternalLink>
          </Fragment>
        ))}
      </>
    );
  }
  if (hrefs.length > 1) {
    // A run of links none of which a search returned: each as written.
    return hrefs.map((other, index) => (
      <Fragment key={other}>
        {index > 0 && " "}
        <ExternalLink {...props} href={other}>
          {index === 0 ? children : (siteOf(other) ?? other)}
        </ExternalLink>
      </Fragment>
    ));
  }
  if (!isInternal(href)) return <ExternalLink {...props} />;
  return (
    <Link
      className={cn("wrap-anywhere font-medium text-primary underline", className)}
      data-streamdown="link"
      href={href}
    >
      {children}
    </Link>
  );
}

/** A link to another site, as streamdown shows it. */
function ExternalLink(props: ChatLinkProps) {
  const StreamdownLink = defaultComponents.a;
  return <StreamdownLink {...props} />;
}

/** Streamdown overrides for the chat's markdown: links go through `ChatLink`. */
export const CHAT_RESPONSE_COMPONENTS: Components = { a: ChatLink };
