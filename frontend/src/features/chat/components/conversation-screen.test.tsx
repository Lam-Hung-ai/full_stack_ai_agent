// @vitest-environment jsdom

import { cleanup, render } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ConversationScreen } from "./conversation-screen";

const shown = vi.fn();
let isOwner = true;
let participants = 1;

vi.mock("./chat-messages", () => ({
  ChatMessages: (props: { sentQuestionId?: string | null; showAuthors?: boolean }) => {
    shown(props);
    return null;
  },
}));
vi.mock("./chat-header", () => ({ ChatHeader: () => null }));
vi.mock("./chat-composer", () => ({
  ChatComposer: () => null,
  ChatFooter: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
}));
vi.mock("@/features/auth", () => ({
  useSession: () => ({ data: { user: { id: "u-guest", name: "Bình" } } }),
}));
vi.mock("@/features/workspaces", () => ({
  useWorkspaces: () => ({ data: { data: [{ id: "w-org", kind: "organization" }] } }),
}));
vi.mock("../hooks/use-conversations", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../hooks/use-conversations")>()),
  useConversation: () => ({ data: { id: "c1", workspace_id: "w-org", is_owner: isOwner } }),
}));
vi.mock("../hooks/use-participants", () => ({
  useParticipants: () => ({
    data: {
      data: Array.from({ length: participants }, (_, index) => ({
        user_id: `u${index}`,
        display_name: `Người ${index}`,
        is_owner: index === 0,
      })),
    },
  }),
}));
vi.mock("../hooks/use-conversation-chat", () => ({
  useConversationChat: () => ({
    rows: [],
    // The question this tab just sent, while its answer streams.
    sentQuestionId: "q-sent",
    status: "streaming",
    error: null,
    isBusy: true,
    isLoading: false,
    isReady: true,
    isSwitching: false,
    loadError: null,
    accessLost: false,
    remoteTurnRunning: false,
    turnElsewhere: false,
    waitingForUser: false,
    waitingForOther: false,
    pendingQuestion: undefined,
    drafts: {},
    canStop: true,
    sendTurn: vi.fn(),
    editTurn: vi.fn(),
    regenerate: vi.fn(),
    answerInterrupt: vi.fn(),
    switchBranch: vi.fn(),
    stop: vi.fn(),
  }),
}));

beforeEach(() => {
  shown.mockReset();
});
afterEach(cleanup);

function lastProps() {
  return shown.mock.calls.at(-1)?.[0];
}

describe("ConversationScreen", () => {
  it("keeps the others' history in view when an invited member sends: no move to the top", () => {
    isOwner = false;
    render(<ConversationScreen conversationId="c1" />);

    expect(lastProps()).toMatchObject({ sentQuestionId: null, showAuthors: true });
  });

  it("does the same for the owner once the chat is shared", () => {
    isOwner = true;
    participants = 2;
    render(<ConversationScreen conversationId="c1" />);

    expect(lastProps()).toMatchObject({ sentQuestionId: null, showAuthors: true });
  });

  it("still moves a question just sent to the top in a chat of one", () => {
    isOwner = true;
    participants = 1;
    render(<ConversationScreen conversationId="c1" />);

    expect(lastProps()).toMatchObject({ sentQuestionId: "q-sent", showAuthors: false });
  });
});
