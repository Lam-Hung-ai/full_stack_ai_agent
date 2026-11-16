"use client";

import { type RefObject, useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { FileSpreadsheetIcon, FileTextIcon, ImageIcon } from "lucide-react";
import { cn } from "@/lib/utils";
import { filesOf, MAX_FILE_BYTES, MAX_FILES } from "../utils/files";

/**
 * Marks a box that takes files dropped for the chat inside it, for a chat
 * shown beside a page with drop zones of its own. With no such box (the chat
 * page) the whole window takes them.
 */
export const CHAT_DROP_ZONE = "data-chat-drop-zone";

function carriesFiles(event: DragEvent): boolean {
  return event.dataTransfer?.types.includes("Files") ?? false;
}

/**
 * Takes files dragged anywhere over the drop zone of the composer at `anchor`
 * (its `CHAT_DROP_ZONE` box, else the window). Returns where the overlay goes
 * while files are dragged over it, else null. Listens in the capture phase so a
 * drop reaches `onFiles` before AI Elements' own handler on the composer form.
 */
export function useFileDrop(
  anchor: RefObject<HTMLElement | null>,
  onFiles: ((files: File[]) => void) | undefined,
): HTMLElement | null {
  const [overlayHost, setOverlayHost] = useState<HTMLElement | null>(null);
  const latest = useRef(onFiles);
  useEffect(() => {
    latest.current = onFiles;
  });
  const enabled = Boolean(onFiles);

  useEffect(() => {
    if (!enabled) return;
    const zone = anchor.current?.closest<HTMLElement>(`[${CHAT_DROP_ZONE}]`) ?? null;
    const target: HTMLElement | Document = zone ?? document;
    // dragenter and dragleave fire for every element crossed; count them so
    // the overlay goes only when the files leave the zone.
    let depth = 0;
    const hide = () => {
      depth = 0;
      setOverlayHost(null);
    };
    const onEnter = (event: DragEvent) => {
      if (!carriesFiles(event)) return;
      depth += 1;
      if (depth === 1) setOverlayHost(zone ?? document.body);
    };
    const onOver = (event: DragEvent) => {
      if (!carriesFiles(event)) return;
      event.preventDefault();
      if (event.dataTransfer) event.dataTransfer.dropEffect = "copy";
    };
    const onLeave = (event: DragEvent) => {
      if (!carriesFiles(event)) return;
      depth = Math.max(0, depth - 1);
      if (depth === 0) setOverlayHost(null);
    };
    const onDrop = (event: DragEvent) => {
      if (!carriesFiles(event)) return;
      // Never let the browser open the file in place of the app.
      event.preventDefault();
      event.stopPropagation();
      hide();
      const files = filesOf(event.dataTransfer);
      if (files.length > 0) latest.current?.(files);
    };
    const listeners = [
      ["dragenter", onEnter],
      ["dragover", onOver],
      ["dragleave", onLeave],
      ["drop", onDrop],
    ] as const;
    for (const [type, listener] of listeners) target.addEventListener(type, listener as EventListener, true);
    // A drag cancelled with Escape or ended elsewhere.
    window.addEventListener("dragend", hide);
    return () => {
      for (const [type, listener] of listeners) {
        target.removeEventListener(type, listener as EventListener, true);
      }
      window.removeEventListener("dragend", hide);
      setOverlayHost(null);
    };
  }, [anchor, enabled]);

  return overlayHost;
}

/** What `ACCEPTED_FILES` takes, in words, with the limits under it. */
const FILE_KINDS = ["Ảnh", "PDF", "Word", "Excel", "Văn bản"];
const LIMITS = `Tối đa ${MAX_FILES} tệp, mỗi tệp ${MAX_FILE_BYTES / 1024 / 1024} MB`;

/**
 * What a screen reader hears while files are dragged over the chat. Kept in
 * a live region mounted before the drag (`ChatDropStatus`): one that appears
 * already filled is often not read out.
 */
export function dropAnnouncement(full: boolean): string {
  return full ? `Đã đính kèm đủ ${MAX_FILES} tệp` : "Thả tệp vào đây để đính kèm";
}

export function ChatDropStatus({ message }: { message: string }) {
  return (
    <span className="sr-only" role="status">
      {message}
    </span>
  );
}

/**
 * Covers the drop zone while files are dragged over it: the page fades behind
 * a frosted layer and three file cards fan out in the middle
 * (`.chat-drop-*` in globals.css).
 */
export function ChatDropOverlay({ host, full }: { host: HTMLElement; full: boolean }) {
  const isWindow = host === document.body;
  return createPortal(
    <div
      className={cn(
        "chat-drop-overlay inset-0 flex items-center justify-center p-6",
        isWindow ? "fixed z-[60]" : "absolute z-40",
      )}
      data-full={full || undefined}
      data-testid="chat-drop-overlay"
    >
      <div className="chat-drop-content flex max-w-md flex-col items-center text-center">
        <div aria-hidden className="relative h-24 w-36">
          <span className="chat-drop-card chat-drop-card-left">
            <ImageIcon className="size-6" />
          </span>
          <span className="chat-drop-card chat-drop-card-right">
            <FileSpreadsheetIcon className="size-6" />
          </span>
          <span className="chat-drop-card chat-drop-card-front">
            <FileTextIcon className="size-7" />
          </span>
        </div>
        <p className="mt-5 font-semibold text-foreground text-xl tracking-tight">
          {full ? `Đã đính kèm đủ ${MAX_FILES} tệp` : "Thả tệp vào đây"}
        </p>
        <p className="mt-1.5 text-balance text-muted-foreground text-sm">
          {full
            ? "Bỏ bớt tệp trong ô soạn câu hỏi để thêm tệp khác."
            : "Thả tệp bất kỳ để đính kèm vào cuộc trò chuyện"}
        </p>
        {!full && (
          <>
            <ul aria-label="Loại tệp nhận" className="mt-4 flex flex-wrap justify-center gap-1.5">
              {FILE_KINDS.map((kind) => (
                <li
                  className="rounded-full border border-border/70 bg-background/70 px-2.5 py-0.5 text-muted-foreground text-xs"
                  key={kind}
                >
                  {kind}
                </li>
              ))}
            </ul>
            <p className="mt-2 text-muted-foreground text-xs">{LIMITS}</p>
          </>
        )}
      </div>
    </div>,
    host,
  );
}
