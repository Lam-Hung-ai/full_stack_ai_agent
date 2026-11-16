// @vitest-environment jsdom

import { useRef } from "react";
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ChatDropOverlay, useFileDrop } from "./chat-drop-zone";

function Composer({ onFiles, full = false }: { onFiles?: (files: File[]) => void; full?: boolean }) {
  const anchor = useRef<HTMLDivElement>(null);
  const host = useFileDrop(anchor, onFiles);
  return (
    <div data-testid="composer" ref={anchor}>
      {host && <ChatDropOverlay full={full} host={host} />}
    </div>
  );
}

const pdf = new File(["%PDF"], "cv.pdf", { type: "application/pdf" });

function withFiles(files: File[] = [pdf]) {
  return { dataTransfer: { types: ["Files"], files, items: [], dropEffect: "none" } };
}

describe("useFileDrop", () => {
  afterEach(cleanup);

  it("covers the whole window and takes files dropped anywhere on it", () => {
    const onFiles = vi.fn();
    render(
      <>
        <p data-testid="elsewhere">Tin nhắn</p>
        <Composer onFiles={onFiles} />
      </>,
    );
    const elsewhere = screen.getByTestId("elsewhere");

    fireEvent.dragEnter(elsewhere, withFiles());
    const overlay = screen.getByTestId("chat-drop-overlay");
    expect(overlay.parentElement).toBe(document.body);
    expect(overlay.classList.contains("fixed")).toBe(true);
    expect(overlay.textContent).toContain("Thả tệp vào đây");

    const drop = withFiles();
    expect(fireEvent.drop(overlay, drop)).toBe(false); // the browser does not open the file
    expect(onFiles).toHaveBeenCalledWith([pdf]);
    expect(screen.queryByTestId("chat-drop-overlay")).toBeNull();
  });

  it("stays within the chat column, leaving the page beside it alone", () => {
    const onFiles = vi.fn();
    render(
      <div>
        <p data-testid="page">Trang khác</p>
        <aside data-chat-drop-zone="" data-testid="column">
          <p data-testid="message">Tin nhắn</p>
          <Composer onFiles={onFiles} />
        </aside>
      </div>,
    );

    fireEvent.dragEnter(screen.getByTestId("page"), withFiles());
    expect(screen.queryByTestId("chat-drop-overlay")).toBeNull();
    expect(fireEvent.drop(screen.getByTestId("page"), withFiles())).toBe(true);
    expect(onFiles).not.toHaveBeenCalled();

    fireEvent.dragEnter(screen.getByTestId("message"), withFiles());
    const overlay = screen.getByTestId("chat-drop-overlay");
    expect(overlay.parentElement).toBe(screen.getByTestId("column"));
    expect(overlay.classList.contains("absolute")).toBe(true);
    fireEvent.drop(overlay, withFiles());
    expect(onFiles).toHaveBeenCalledWith([pdf]);
  });

  it("goes away only once the files leave the zone, or the drag ends", () => {
    render(
      <>
        <p data-testid="a">A</p>
        <p data-testid="b">B</p>
        <Composer onFiles={vi.fn()} />
      </>,
    );
    fireEvent.dragEnter(screen.getByTestId("a"), withFiles());
    fireEvent.dragEnter(screen.getByTestId("b"), withFiles());
    fireEvent.dragLeave(screen.getByTestId("a"), withFiles());
    expect(screen.getByTestId("chat-drop-overlay")).toBeTruthy();
    fireEvent.dragLeave(screen.getByTestId("b"), withFiles());
    expect(screen.queryByTestId("chat-drop-overlay")).toBeNull();

    fireEvent.dragEnter(screen.getByTestId("a"), withFiles());
    act(() => {
      window.dispatchEvent(new Event("dragend"));
    });
    expect(screen.queryByTestId("chat-drop-overlay")).toBeNull();
  });

  it("ignores dragged text and does nothing when files cannot be attached", () => {
    const { rerender } = render(<Composer onFiles={vi.fn()} />);
    const composer = screen.getByTestId("composer");
    fireEvent.dragEnter(composer, { dataTransfer: { types: ["text/plain"] } });
    expect(screen.queryByTestId("chat-drop-overlay")).toBeNull();

    rerender(<Composer />);
    fireEvent.dragEnter(composer, withFiles());
    expect(screen.queryByTestId("chat-drop-overlay")).toBeNull();
  });

  it("says so when the composer already holds as many files as it takes", () => {
    render(<Composer full onFiles={vi.fn()} />);
    fireEvent.dragEnter(screen.getByTestId("composer"), withFiles());
    expect(screen.getByTestId("chat-drop-overlay").textContent).toContain("Đã đính kèm đủ 10 tệp");
  });
});
