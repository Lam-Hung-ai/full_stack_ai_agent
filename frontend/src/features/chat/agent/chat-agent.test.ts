import { afterEach, describe, expect, it, vi } from "vitest";
import { markSignedIn, markSignedOut } from "@/lib/auth/session";
import { TURN_EVENT, ChatAgent } from "./chat-agent";

function sse(events: object[]): Response {
  const body = events.map((event) => `data: ${JSON.stringify(event)}\n\n`).join("");
  return new Response(body, { headers: { "Content-Type": "text/event-stream" } });
}

const turn = (assistantId: string) => [
  { type: "RUN_STARTED", threadId: "c1", runId: "server-run" },
  {
    type: "CUSTOM",
    name: TURN_EVENT,
    value: { conversationId: "c1", userTurnId: "u1", assistantTurnId: assistantId, status: "running" },
  },
  { type: "TEXT_MESSAGE_START", messageId: "m1", role: "assistant" },
  { type: "TEXT_MESSAGE_CONTENT", messageId: "m1", delta: "Chào" },
  { type: "TEXT_MESSAGE_END", messageId: "m1" },
  {
    type: "CUSTOM",
    name: TURN_EVENT,
    value: { conversationId: "c1", userTurnId: "u1", assistantTurnId: assistantId, status: "completed" },
  },
  { type: "RUN_FINISHED", threadId: "c1", runId: "server-run" },
];

afterEach(() => {
  vi.unstubAllGlobals();
  markSignedOut();
});

describe("ChatAgent", () => {
  it("sends only the new turn as the application DTO", async () => {
    markSignedIn();
    const fetchMock = vi.fn(async () => sse(turn("a1")));
    vi.stubGlobal("fetch", fetchMock);
    const agent = new ChatAgent({
      conversationId: "c1",
      initialMessages: [{ id: "old", role: "user", content: "trước" }],
    });

    await agent.sendTurn({
      parentTurnId: "a0",
      turn: { id: "u1", text: "Xin chào", fileIds: [] },
    });

    const [url, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe("/api/v1/conversations/c1/turns");
    expect(JSON.parse(String(init.body))).toEqual({
      parent_turn_id: "a0",
      turn: { id: "u1", text: "Xin chào", file_ids: [] },
    });
    // The session is the cookies; the page holds no token to send.
    const headers = new Headers(init.headers);
    expect(headers.get("X-Session-Mode")).toBe("cookie");
    expect(headers.has("Authorization")).toBe(false);
    expect(init.credentials).toBe("include");
    expect(agent.messages.map((m) => [m.id, m.role, m.content])).toEqual([
      ["old", "user", "trước"],
      ["u1", "user", "Xin chào"],
      ["m1", "assistant", "Chào"],
    ]);
  });

  it("reports the SQL assistant row through the custom event", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => sse(turn("a9"))));
    const agent = new ChatAgent({ conversationId: "c1" });
    const statuses: string[] = [];
    agent.subscribe({
      onCustomEvent: ({ event }) => {
        if (event.name === TURN_EVENT) {
          const value = event.value as { assistantTurnId: string; status: string };
          statuses.push(`${value.assistantTurnId}:${value.status}`);
        }
      },
    });
    await agent.sendTurn({ parentTurnId: null, turn: { id: "u1", text: "x", fileIds: [] } });
    expect(statuses).toEqual(["a9:running", "a9:completed"]);
  });

  it("surfaces an API error before the stream with its status", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () =>
        Response.json({ error: { code: "assistant_active" } }, { status: 409 }),
      ),
    );
    const agent = new ChatAgent({ conversationId: "c1" });
    agent.subscribe({ onRunFailed: () => undefined });
    await expect(
      agent.sendTurn({ parentTurnId: null, turn: { id: "u1", text: "x", fileIds: [] } }),
    ).rejects.toMatchObject({ status: 409, payload: { error: { code: "assistant_active" } } });
  });

  it("edits and regenerates through their own routes", async () => {
    const fetchMock = vi.fn(async () => sse(turn("a2")));
    vi.stubGlobal("fetch", fetchMock);
    const agent = new ChatAgent({ conversationId: "c1" });

    await agent.editTurn({
      userTurnId: "u0",
      turn: { id: "u1", text: "Đã sửa", fileIds: [] },
    });
    await agent.regenerate({ assistantTurnId: "a1" });

    const [editUrl, editInit] = fetchMock.mock.calls[0] as unknown as [string, RequestInit];
    expect(editUrl).toBe("/api/v1/conversations/c1/turns/u0/edit");
    expect(JSON.parse(String(editInit.body))).toEqual({
      turn: { id: "u1", text: "Đã sửa", file_ids: [] },
    });
    const [regenerateUrl, regenerateInit] = fetchMock.mock.calls[1] as unknown as [
      string,
      RequestInit,
    ];
    expect(regenerateUrl).toBe("/api/v1/conversations/c1/turns/a1/regenerate");
    expect(regenerateInit.body).toBeUndefined();
  });

  it("lets the server decide what a paused turn still waits on", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => sse(turn("a1"))));
    const agent = new ChatAgent({ conversationId: "c1" });
    agent.pendingInterrupts = [{ id: "i1", reason: "input_required" }];

    await expect(
      agent.sendTurn({ parentTurnId: "a0", turn: { id: "u2", text: "khác", fileIds: [] } }),
    ).resolves.toBeDefined();
  });

  it("resumes with the SDK's ResumeEntry shape", async () => {
    const fetchMock = vi.fn(async () => sse(turn("a1")));
    vi.stubGlobal("fetch", fetchMock);
    const agent = new ChatAgent({ conversationId: "c1" });

    await agent.resume({
      assistantTurnId: "a1",
      resume: [{ interruptId: "i1", status: "resolved", payload: { answer: "CSV" } }],
    });

    const [url, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe("/api/v1/conversations/c1/turns/a1/resume");
    expect(JSON.parse(String(init.body))).toEqual({
      resume: [{ interruptId: "i1", status: "resolved", payload: { answer: "CSV" } }],
    });
  });

  it("attaches through connect without a body", async () => {
    const fetchMock = vi.fn(async () =>
      sse([
        { type: "RUN_STARTED", threadId: "c1", runId: "r" },
        {
          type: "MESSAGES_SNAPSHOT",
          messages: [{ id: "u1", role: "user", content: "hỏi" }],
        },
        { type: "TEXT_MESSAGE_START", messageId: "m1", role: "assistant" },
        { type: "TEXT_MESSAGE_CONTENT", messageId: "m1", delta: "đang" },
        { type: "TEXT_MESSAGE_END", messageId: "m1" },
        { type: "RUN_FINISHED", threadId: "c1", runId: "r" },
      ]),
    );
    vi.stubGlobal("fetch", fetchMock);
    const agent = new ChatAgent({ conversationId: "c1" });
    agent.abortRun(); // a previous stream was left when switching away

    await agent.attach();

    const [url, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe("/api/v1/conversations/c1/connect");
    expect(init.body).toBeUndefined();
    expect(agent.messages.map((m) => m.id)).toEqual(["u1", "m1"]);
  });
});
