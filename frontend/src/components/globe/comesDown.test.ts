import { describe, expect, it } from "vitest";
import { answerAt, areaRing, bandRing, howSaid, type Estimate } from "./comesDown";

describe("where it would come down (IMP-2)", () => {
  it("shows the last answer that was known, never a later one", () => {
    const t = [1, 2, 4];
    expect([0.5, 1, 1.9, 2, 3.99, 4, 9, null].map((x) => answerAt(t, x))).toEqual([-1, 0, 0, 1, 1, 2, 2, 2]);
    expect(answerAt([], 3)).toBe(-1);
  });
  it("the band: between two distances to both sides of the bearing; all round - the outer circle alone", () => {
    const r = bandRing(100, 300, 90, 10), far = r.map(([n, e]) => Math.hypot(n, e));
    expect(Math.min(...far)).toBeCloseTo(100); expect(Math.max(...far)).toBeCloseTo(300);
    expect(r[0]).toEqual(r[r.length - 1]);
    expect(r.every(([, e]) => e > 0)).toBe(true);                    // to the east
    expect(bandRing(0, 300, 40, 180).every(([n, e]) => Math.abs(Math.hypot(n, e) - 300) < 1e-6)).toBe(true);
  });
  it("the area passes through every distance it was given", () => {
    const r = areaRing([100, 200, 300, 400]);
    expect(r).toHaveLength(17);
    expect([0, 4, 8, 12, 16].map((i) => Math.round(Math.hypot(...r[i])))).toEqual([100, 200, 300, 400, 100]);
    expect(Math.round(r[4][1])).toBe(200);                           // the second one is east
  });
  it("says how it was worked out", () => {
    const e = { state: ["holds", "holds", "sinks", "falls", "falls", "hovered", "ground"], how: ["typical", "own", "now", "drag", "pushed", "none", "none"],
      glide: { mid: [10, 12, 9, null, null, null, null], low: [6, 7, 8, null, null, null, null], high: [18, 15, 10, null, null, null, null] } } as unknown as Estimate;
    expect([0, 1, 2, 3, 4, 5, 6, -1].map((k) => howSaid(e, k).key)).toEqual(["downTypical", "downOwn", "downSinks", "downFalls", "downPushed", "downHovered", "downGround", "downUnknown"]);
    expect(howSaid(e, 0).glide).toEqual([10, 6, 18]);
    expect(howSaid(e, 3).glide).toBeNull();
  });
});
