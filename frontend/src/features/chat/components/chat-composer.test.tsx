// @vitest-environment jsdom

import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ChatComposer } from "./chat-composer";

afterEach(cleanup);

function composer(lockedReason?: string) {
  return (
    <ChatComposer
      disabled={!!lockedReason}
      lockedReason={lockedReason}
      onSubmit={vi.fn(async () => true)}
      status="ready"
    />
  );
}

describe("ChatComposer", () => {
  it("locks typing while a turn runs elsewhere and keeps the draft", () => {
    const { rerender } = render(composer());
    const box = screen.getByRole("textbox") as HTMLTextAreaElement;
    fireEvent.change(box, { target: { value: "Nháp của tôi" } });
    expect(screen.queryByText("Đang có lượt chạy")).toBeNull();

    rerender(composer("Đang có lượt chạy"));
    expect(screen.getByText("Đang có lượt chạy")).toBeTruthy();
    expect(box.disabled).toBe(true);
    expect(box.value).toBe("Nháp của tôi");

    rerender(composer());
    expect(box.disabled).toBe(false);
    expect(box.value).toBe("Nháp của tôi");
  });
});
