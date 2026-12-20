// @vitest-environment jsdom

import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, beforeAll, describe, expect, it, vi } from "vitest";
import type { OrganizationMember, Participant } from "../api/participants-api";
import { ParticipantsDialog } from "./participants-dialog";

const mutate = vi.fn();
const participants: Participant[] = [
  { user_id: "u-owner", display_name: "Chủ An", is_owner: true },
  { user_id: "u-guest", display_name: "Bình", is_owner: false },
];
const members: OrganizationMember[] = [
  { id: "m1", user_id: "u-owner", name: "Chủ An", email: "an@example.com", joined_at: "", roles: [] },
  { id: "m2", user_id: "u-guest", name: "Bình", email: "binh@example.com", joined_at: "", roles: [] },
  { id: "m3", user_id: "u-new", name: "Cường", email: "cuong@example.com", joined_at: "", roles: [] },
];

vi.mock("../hooks/use-participants", () => ({
  useParticipants: () => ({ data: { data: participants }, isPending: false, isError: false }),
  useSetParticipants: () => ({ mutate, isPending: false, error: null }),
  useOrganizationMembers: () => ({ data: members, isPending: false, isError: false }),
}));

beforeAll(() => {
  // cmdk measures and scrolls its list; jsdom has neither.
  globalThis.ResizeObserver ??= class {
    observe() {}
    unobserve() {}
    disconnect() {}
  };
  Element.prototype.scrollIntoView ??= () => {};
});

afterEach(() => {
  cleanup();
  mutate.mockReset();
});

function renderDialog(canManage: boolean) {
  render(
    <ParticipantsDialog
      canManage={canManage}
      conversationId="c1"
      onClose={vi.fn()}
      organizationId="o1"
    />,
  );
  return screen.getByRole("dialog", { name: "Chat chung" });
}

describe("ParticipantsDialog", () => {
  it("lets the owner remove a member and marks the owner", () => {
    const dialog = renderDialog(true);
    const list = within(dialog).getByRole("list", { name: "Người tham gia" });

    expect(within(list).getByText("Chủ", { exact: true })).toBeTruthy();
    fireEvent.click(within(list).getByRole("button", { name: "Xóa quyền Bình" }));

    expect(mutate).toHaveBeenCalledWith([]);
  });

  it("adds a member picked by name, keeping those already invited", () => {
    const dialog = renderDialog(true);

    fireEvent.change(within(dialog).getByLabelText("Thêm thành viên"), {
      target: { value: "Cường" },
    });
    fireEvent.click(screen.getByRole("option", { name: /Cường/ }));

    expect(mutate).toHaveBeenCalledWith(["u-guest", "u-new"]);
  });

  it("only lists the people for an invited member", () => {
    const dialog = renderDialog(false);

    expect(within(dialog).getByText("Chủ An")).toBeTruthy();
    expect(within(dialog).queryByLabelText("Thêm thành viên")).toBeNull();
    expect(within(dialog).queryByRole("button", { name: /Xóa quyền/ })).toBeNull();
  });
});
