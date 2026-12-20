import { describe, expect, it } from "vitest";
import type { OrganizationMember, Participant } from "../api/participants-api";
import { invitableMembers, invitedIds, isSharedChat, withoutSharedChat } from "./participants";

const owner: Participant = { user_id: "u-owner", display_name: "Chủ An", is_owner: true };
const guest: Participant = { user_id: "u-guest", display_name: "Bình", is_owner: false };

function member(userId: string, name: string): OrganizationMember {
  return { user_id: userId, name, email: `${userId}@example.com` };
}

describe("invitedIds", () => {
  it("lists invited members only, never the owner", () => {
    expect(invitedIds([owner, guest])).toEqual(["u-guest"]);
    expect(invitedIds([owner])).toEqual([]);
  });
});

describe("invitableMembers", () => {
  it("drops the owner and members already in the chat", () => {
    const members = [member("u-owner", "Chủ An"), member("u-guest", "Bình"), member("u-new", "Cường")];
    expect(invitableMembers(members, ["u-owner", "u-guest"]).map((m) => m.user_id)).toEqual(["u-new"]);
  });
});

describe("isSharedChat", () => {
  it("is shared for an invited member", () => {
    expect(isSharedChat(false, undefined)).toBe(true);
  });

  it("is shared for the owner once someone is invited", () => {
    expect(isSharedChat(true, [owner])).toBe(false);
    expect(isSharedChat(true, [owner, guest])).toBe(true);
  });

  it("is not shared while unknown", () => {
    expect(isSharedChat(undefined, undefined)).toBe(false);
  });
});

describe("withoutSharedChat", () => {
  const chat = (id: string) => ({
    id,
    title: id,
    workspace_id: "w",
    owner: { user_id: "u-owner", display_name: "Chủ An" },
    created_at: "",
    updated_at: "",
  });
  const list = {
    data: [chat("c1"), chat("c2")],
    pagination: { page: 1, page_size: 50, total_items: 2, total_pages: 1, has_next_page: false, has_previous_page: false },
  };

  it("drops the chat the user lost access to", () => {
    expect(withoutSharedChat(list, "c1")?.data.map((item) => item.id)).toEqual(["c2"]);
  });

  it("leaves the list as it is otherwise", () => {
    expect(withoutSharedChat(list, "c9")).toBe(list);
    expect(withoutSharedChat(undefined, "c1")).toBeUndefined();
  });
});
