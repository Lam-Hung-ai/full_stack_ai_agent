import type { Message } from "@ag-ui/client";
import { describe, expect, it } from "vitest";
import type { RowView } from "../types/chat.types";
import {
  INTERACTION_ACTIVITY,
  answerLines,
  interactionOf,
  questionsOf,
  toResumeEntries,
  waitingInteractions,
  withAnswers,
} from "./interactions";

function activity(id: string, content: Record<string, unknown>, activityType = INTERACTION_ACTIVITY) {
  return { id, role: "activity", activityType, content } as unknown as Message;
}

const question = activity("a1", {
  action_id: "act-1",
  interrupt_id: "int-1",
  kind: "user_question",
  status: "waiting",
  questions: [{ question: "Vị trí nào?", options: [], multi_select: false }],
});
const approval = activity("a2", {
  action_id: "act-2",
  interrupt_id: "int-2",
  kind: "tool_approval",
  status: "waiting",
  tool_name: "create_file",
});
const answered = activity("a3", { action_id: "act-3", interrupt_id: "int-3", kind: "user_question", status: "answered" });

function row(content: Message[]): RowView {
  return { id: "r1", role: "assistant", status: "requires_action", content, siblingIds: ["r1"] };
}

describe("interactions", () => {
  it("reads only the interaction activities the backend wrote", () => {
    expect(questionsOf(interactionOf(question as never)!)[0].question).toBe("Vị trí nào?");
    expect(interactionOf(activity("x", { interrupt_id: "i" }) as never)).toBeNull();
    expect(interactionOf(activity("y", { interrupt_id: "i", status: "waiting" }, "other") as never)).toBeNull();
  });

  it("lists what still waits for an answer", () => {
    const text = { id: "m1", role: "assistant", content: "Chờ chút" } as Message;
    expect(waitingInteractions(row([text, question, approval, answered])).map((item) => item.interrupt_id)).toEqual([
      "int-1",
      "int-2",
    ]);
  });

  it("turns answers into resume entries", () => {
    expect(toResumeEntries({ "int-1": { answers: [{ selected: ["Kế toán"] }] }, "int-2": { approved: false } })).toEqual([
      { interruptId: "int-1", status: "resolved", payload: { answers: [{ selected: ["Kế toán"] }] } },
      { interruptId: "int-2", status: "resolved", payload: { approved: false } },
    ]);
  });

  it("shows a row as answered before the server confirms it", () => {
    const next = withAnswers(row([question, approval]), { "int-1": { answers: [{ selected: ["Kế toán"] }] } });

    expect(next.status).toBe("running");
    expect(interactionOf(next.content[0] as never)).toMatchObject({
      status: "answered",
      response: { answers: [{ selected: ["Kế toán"] }] },
    });
    expect(interactionOf(next.content[1] as never)?.status).toBe("waiting");
  });

  it("still reads a turn saved with one free-text question and a string answer", () => {
    const old = interactionOf(
      activity("o1", { interrupt_id: "i", status: "answered", question: "Phòng nào?", response: "Phòng A" }) as never,
    )!;

    expect(questionsOf(old)).toEqual([{ question: "Phòng nào?", options: [], multi_select: false }]);
    expect(answerLines(old)).toEqual(["Phòng A"]);
  });

  it("writes one line per question: the picks, then the typed text", () => {
    const now = interactionOf(
      activity("n1", {
        interrupt_id: "i",
        status: "answered",
        response: { answers: [{ selected: ["Email", "Zalo"], text: "SMS" }, { selected: [], text: "An" }] },
      }) as never,
    )!;

    expect(answerLines(now)).toEqual(["Email, Zalo, SMS", "An"]);
  });
});
