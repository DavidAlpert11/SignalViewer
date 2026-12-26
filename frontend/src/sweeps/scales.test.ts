import { describe, expect, it } from "vitest";
import { fmtValue, niceTicks, roundOutward } from "./scales";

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

// the same cases stand in backend/tests/test_sweep_numbers.py: one value is never written two ways
const WRITTEN: [number, string][] = [[18.715, "18.72"], [4682.5, "4683"], [2.5, "2.5"], [0.12345, "0.1235"], [-18.715, "-18.72"], [18.7149, "18.71"], [28583.4, "28583"], [1234567.5, "1234568"], [4.565, "4.565"], [1.0005, "1.001"], [99995, "99995"], [9.9995, "10"], [0.0010005, "0.001001"]];
describe("fmtValue rounds as the server does", () => {
  it.each(WRITTEN)("%f", (v, want) => {
    expect(fmtValue(v)).toBe(want);
    expect(fmtValue(Math.fround(v))).toBe(want);                 // as a column of an answer comes
  });
});
