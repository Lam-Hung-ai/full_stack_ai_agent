// @vitest-environment jsdom

import { afterEach, describe, expect, it, vi } from "vitest";

import { copyText } from "./clipboard";

function setSecureContext(isSecure: boolean, writeText?: (text: string) => Promise<void>) {
  Object.defineProperty(window, "isSecureContext", { configurable: true, value: isSecure });
  Object.defineProperty(navigator, "clipboard", {
    configurable: true,
    value: writeText ? { writeText } : undefined,
  });
}

function stubExecCommand(result: boolean) {
  const execCommand = vi.fn((command: string) => {
    void command;
    return result;
  });
  Object.defineProperty(document, "execCommand", { configurable: true, value: execCommand });
  return execCommand;
}

afterEach(() => {
  document.body.innerHTML = "";
});

describe("copyText", () => {
  it("uses the Clipboard API on HTTPS", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    setSecureContext(true, writeText);
    const execCommand = stubExecCommand(true);

    await expect(copyText("https://chat.example/s/abc")).resolves.toBe(true);
    expect(writeText).toHaveBeenCalledWith("https://chat.example/s/abc");
    expect(execCommand).not.toHaveBeenCalled();
  });

  it("falls back to execCommand on plain HTTP, where navigator.clipboard is missing", async () => {
    setSecureContext(false);
    let copiedValue = "";
    const execCommand = stubExecCommand(true);
    execCommand.mockImplementation(() => {
      copiedValue = document.querySelector("textarea")?.value ?? "";
      return true;
    });

    await expect(copyText("http://192.168.1.10/s/abc")).resolves.toBe(true);
    expect(execCommand).toHaveBeenCalledWith("copy");
    expect(copiedValue).toBe("http://192.168.1.10/s/abc");
    expect(document.querySelector("textarea")).toBeNull();
  });

  it("falls back when the Clipboard API is denied", async () => {
    setSecureContext(true, vi.fn().mockRejectedValue(new DOMException("denied", "NotAllowedError")));
    stubExecCommand(true);

    await expect(copyText("link")).resolves.toBe(true);
  });

  it("puts the hidden textarea inside the open dialog so its focus trap keeps the selection", async () => {
    setSecureContext(false);
    const dialog = document.createElement("div");
    dialog.setAttribute("role", "dialog");
    const button = document.createElement("button");
    dialog.appendChild(button);
    document.body.appendChild(dialog);
    button.focus();
    let parent: Element | null = null;
    stubExecCommand(true).mockImplementation(() => {
      parent = document.querySelector("textarea")?.parentElement ?? null;
      return true;
    });

    await copyText("link");
    expect(parent).toBe(dialog);
    expect(document.activeElement).toBe(button);
  });

  it("reports failure when both ways are blocked", async () => {
    setSecureContext(false);
    stubExecCommand(false);

    await expect(copyText("link")).resolves.toBe(false);
  });
});
