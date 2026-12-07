import { describe, expect, it } from "vitest";
import { niceTicks, roundOutward } from "./scales";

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

// R48-A3: the value offered for a blocking limit - short, and still letting its set through
describe("roundOutward", () => {
  it("rounds up an 'at most' and down an 'at least', to 4 digits", () => {
    expect(roundOutward(3.42187, "<=")).toBe(3.422);
    expect(roundOutward(3.42187, ">=")).toBe(3.421);
    expect(roundOutward(-0.0123456, "<=")).toBe(-0.01234);
    expect(roundOutward(1234567, ">=")).toBe(1234000);
  });
  it("keeps a value that is already short", () => {
    expect(roundOutward(5, "<=")).toBe(5);
    expect(roundOutward(0.25, ">=")).toBe(0.25);
    expect(roundOutward(0, "<=")).toBe(0);
  });
});
