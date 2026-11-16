import type { ComponentProps } from "react";
import { defaultRehypePlugins, type Streamdown } from "streamdown";

type RehypePlugins = NonNullable<ComponentProps<typeof Streamdown>["rehypePlugins"]>;

/** The part of a hast tree this plugin reads (hast's own types are not a dependency). */
type Node = {
  type: string;
  tagName?: string;
  value?: string;
  properties?: Record<string, unknown>;
  children?: Node[];
};

/** Attribute that carries the URLs of the citations merged into one link. */
export const CITATION_GROUP = "data-cite-group";
const GROUP_PROPERTY = "dataCiteGroup";
/** The text of each merged link, in the same order (one word each). */
export const CITATION_TEXTS = "data-cite-texts";
const TEXTS_PROPERTY = "dataCiteTexts";

function webHref(node: Node): string | null {
  if (node.type !== "element" || node.tagName !== "a") return null;
  const href = node.properties?.href;
  return typeof href === "string" && /^https?:\/\//i.test(href) ? href : null;
}

function linkText(node: Node): string {
  return (node.children ?? []).map((child) => child.value ?? "").join("").trim();
}

/** A citation's text is a site ("vnexpress.net"): one word, no spaces. */
function isCitation(node: Node): boolean {
  return !!webHref(node) && /^\S+$/.test(linkText(node));
}

function isBlank(node: Node | undefined): boolean {
  return node?.type === "text" && !node.value?.trim();
}

/**
 * Merges citations written one after another (`[a.vn](…) [b.vn](…)`) into
 * the first link, its other URLs in `data-cite-group`, so they show as one
 * chip "a +1" whose card pages through them (S18).
 */
function groupCitations(parent: Node) {
  const children = parent.children;
  if (!children) return;
  const kept: Node[] = [];
  for (let index = 0; index < children.length; index += 1) {
    const node = children[index] as Node;
    kept.push(node);
    if (!isCitation(node)) {
      groupCitations(node);
      continue;
    }
    const hrefs = [webHref(node) as string];
    const texts = [linkText(node)];
    let next = index + 1;
    while (true) {
      const gap = isBlank(children[next]) ? 1 : 0;
      const candidate = children[next + gap];
      if (!candidate || !isCitation(candidate)) break;
      hrefs.push(webHref(candidate) as string);
      texts.push(linkText(candidate));
      next += gap + 1;
    }
    if (hrefs.length > 1) {
      // The texts go too: links no search returned are shown as written.
      node.properties = {
        ...node.properties,
        [GROUP_PROPERTY]: hrefs.join(" "),
        [TEXTS_PROPERTY]: texts.join(" "),
      };
      index = next - 1;
    }
  }
  parent.children = kept;
}

function rehypeCitationGroups() {
  return (tree: Node) => groupCitations(tree);
}

/** Streamdown's own rehype plugins (raw HTML, sanitize, harden), then ours. */
export const CHAT_REHYPE_PLUGINS: RehypePlugins = [
  ...Object.values(defaultRehypePlugins),
  rehypeCitationGroups,
];
