// @vitest-environment jsdom

import { Activity, StrictMode } from "react";
import { act, cleanup, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { useRouteShown } from "./use-route-shown";

afterEach(() => {
  cleanup();
  vi.useRealTimers();
});

function Probe() {
  return <p>{useRouteShown() ? "shown" : "hidden"}</p>;
}

function page(mode: "visible" | "hidden") {
  return (
    <StrictMode>
      <Activity mode={mode}>
        <Probe />
      </Activity>
    </StrictMode>
  );
}

describe("useRouteShown", () => {
  it("stays shown through StrictMode's double effect on mount", async () => {
    vi.useFakeTimers();
    render(page("visible"));
    await act(async () => vi.runAllTimers());

    expect(screen.getByText("shown")).toBeTruthy();
  });

  it("is false while the page is hidden and true again once shown", async () => {
    const { container, rerender } = render(page("visible"));

    rerender(page("hidden"));
    // A hidden Activity renders at the lowest priority.
    await waitFor(() => expect(container.textContent).toBe("hidden"));

    rerender(page("visible"));
    await waitFor(() => expect(container.textContent).toBe("shown"));
  });
});
