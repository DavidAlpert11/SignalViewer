import { describe, expect, it } from "vitest";
import { niceTicks } from "./scales";

// TR13 (owner, 2026-12-06: "the Y axis has no numbers"): an axis's numbers - nice steps between its ends
describe("niceTicks", () => {
  it("keeps the first tick when the division rounds up (0.1 / 0.05)", () => {
    expect(niceTicks(0.1, 0.3, 5)).toEqual([0.1, 0.15, 0.2, 0.25, 0.3]);
    expect(niceTicks(Math.fround(0.1), Math.fround(0.3), 5)).toEqual([0.1, 0.15, 0.2, 0.25, 0.3]);   // a float32 column
  });
  it("gives a few whole steps for counts", () => {
    expect(niceTicks(0, 6, 5)).toEqual([0, 2, 4, 6]);
  });
});
