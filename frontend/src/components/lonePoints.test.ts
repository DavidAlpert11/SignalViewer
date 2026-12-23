import { describe, expect, it } from "vitest";
import { countInfinite, lonePoints, padFlat } from "./lonePoints";

describe("lonePoints (RB-1: no sample is left out of the picture)", () => {
  it("a one-sample signal is a marker", () => { expect(lonePoints([7])).toEqual([0]); });
  it("one valid sample between two gaps", () => { expect(lonePoints([1, 2, null, null, 50, null, 3, 4])).toEqual([4]); });
  it("finite values beside infinite ones (read as gaps)", () => { expect(lonePoints([1, null, null, null, 2])).toEqual([0, 4]); });
  it("a line's samples are not markers", () => { expect(lonePoints([1, 2, 3, null, 4, 5])).toEqual([]); });
  it("rows of another signal (undefined) are not gaps", () => {
    expect(lonePoints([1, undefined, 2, null, undefined, 3, undefined, null])).toEqual([5]);
    expect(lonePoints([undefined, 1, undefined, 2])).toEqual([]);
  });
  it("only the window asked for, judged by the neighbours outside it", () => {
    const y = [null, 5, null, 1, 2, null, 9];
    expect(lonePoints(y, 3, 6)).toEqual([6]);
    expect(lonePoints(y, 4, 4)).toEqual([]);       // 2 has a neighbour left of the window
    expect(lonePoints(y, 0, 2)).toEqual([1]);
  });
  it("counts infinite values, not NaN", () => { expect(countInfinite(new Float64Array([1, Infinity, NaN, -Infinity]))).toBe(2); });
  it("one sample gets a time window around it", () => {
    expect(padFlat(0, 0)).toEqual([-0.5, 0.5]);
    expect(padFlat(1, 3)).toEqual([1, 3]);
    const [a, b] = padFlat(1000, 1000); expect(a).toBeLessThan(1000); expect(b).toBeGreaterThan(1000);
  });
});
