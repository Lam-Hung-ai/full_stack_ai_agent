import { describe, expect, it } from "vitest";
import type { OrganizationMember, Participant } from "../api/participants-api";
import { invitableMembers, invitedIds, isSharedChat } from "./participants";

const owner: Participant = { user_id: "u-owner", display_name: "Chủ An", is_owner: true };
const guest: Participant = { user_id: "u-guest", display_name: "Bình", is_owner: false };

function member(userId: string, name: string): OrganizationMember {
  return { id: `m-${userId}`, user_id: userId, name, email: `${userId}@example.com`, joined_at: "", roles: [] };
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
