import { describe, expect, it } from "vitest";

import { randomId } from "./random-id";

describe("randomId", () => {
  it("is 32 hex characters and differs each call", () => {
    const first = randomId();
    expect(first).toMatch(/^[0-9a-f]{32}$/);
    expect(randomId()).not.toBe(first);
  });
});
