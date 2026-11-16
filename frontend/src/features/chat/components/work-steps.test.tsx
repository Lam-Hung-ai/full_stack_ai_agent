import { describe, expect, it } from "vitest";
import type { WorkStep } from "../utils/answer-blocks";
import { toolCards } from "./work-steps";

const step = (id: string, name: string, result?: { content: string; error?: string }) =>
  ({
    kind: "tool",
    id,
    call: { id, type: "function", function: { name, arguments: "{}" } },
    result: result && { id: `r-${id}`, role: "tool", toolCallId: id, ...result },
  }) as WorkStep;

const Card = () => null;

describe("toolCards", () => {
  it("gives a card to each successful call of a tool that has one", () => {
    const cards = toolCards(
      [
        step("1", "plan_trip", { content: JSON.stringify({ days: 3 }) }),
        step("2", "plan_trip", { content: "Không lập được", error: "error" }),
        step("3", "get_current_time", { content: "{}" }),
        step("4", "plan_trip"),
      ],
      { plan_trip: Card },
    );

    expect(cards).toEqual([{ id: "1", Card, result: { days: 3 } }]);
  });
});
