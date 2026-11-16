import type { ComponentType } from "react";

/** What a tool card gets: the tool's result, parsed from JSON when it is JSON. */
export type ToolCardProps = { result: unknown };

/**
 * Tools whose result is shown as a card under the agent's work, outside the
 * folded steps, beside the usual step line (S19, after hr-ai). A card checks
 * the result's shape and renders nothing for one it does not understand; a
 * failed call gets no card. Add `tool_name: Card` here with the tool.
 */
export const TOOL_CARDS: Record<string, ComponentType<ToolCardProps>> = {};
