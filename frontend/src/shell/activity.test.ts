import { describe, expect, it } from "vitest";
import { HOUR_MS, someoneThere, touched } from "./activity";

describe("SWP-1: somebody at the page", () => {
  it("an hour without a key or a pointer: nobody", () => {
    touched(1000);
    expect(someoneThere(1000 + HOUR_MS - 1)).toBe(true);
    expect(someoneThere(1000 + HOUR_MS)).toBe(false);
    touched(1000 + HOUR_MS);
    expect(someoneThere(1000 + HOUR_MS + 1)).toBe(true);
  });
});
