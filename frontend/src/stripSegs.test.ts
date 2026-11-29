import { describe, expect, it } from "vitest";
import { packSegs, segIndexAt, type Seg } from "./stripSegs";

describe("packSegs (1.40: a row with thousands of stretches)", () => {
  it("leaves a few stretches as they are", () => {
    const segs: Seg[] = [{ a: 0, b: 5, label: "A" }, { a: 5, b: 10, label: "B" }];
    expect(packSegs(segs, 0, 10)).toBe(segs);
  });
  it("draws runs of tiny stretches as one block counting them, keeping the wide ones", () => {
    const segs: Seg[] = [{ a: 0, b: 100, label: "WIDE" }];
    for (let i = 0; i < 4000; i++) segs.push({ a: 100 + i * 0.01, b: 100 + (i + 1) * 0.01, label: String(i % 3) });
    segs.push({ a: 140, b: 200, label: "END" });
    const out = packSegs(segs, 0, 200);
    expect(out.map((s) => s.label)).toEqual(["WIDE", "", "END"]);
    expect(out[1].many).toBe(4000);
    expect([out[1].a, out[1].b]).toEqual([100, 140]);
  });
  it("finds the stretch under a time", () => {
    const segs: Seg[] = [{ a: 0, b: 1, label: "A" }, { a: 1, b: 3, label: "B" }, { a: 5, b: 6, label: "C" }];
    expect([segIndexAt(segs, 0.5), segIndexAt(segs, 1), segIndexAt(segs, 4), segIndexAt(segs, 5.5), segIndexAt(segs, -1)]).toEqual([0, 1, -1, 2, -1]);
  });
});
