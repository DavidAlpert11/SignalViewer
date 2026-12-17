import { describe, expect, it } from "vitest";
import type { RunInfo } from "./api";
import { runsBehind } from "./values";

describe("runsBehind", () => {
  it("counts a made signal as the files it was made from, through several steps", () => {
    const runs = [
      { id: "f1", format: "csv", signals: [] },
      { id: "derived", format: "derived", signals: [
        { id: "derived/e.roll", sources: ["f1/q_w", "f1/q_x"] },
        { id: "derived/twice", sources: ["derived/e.roll"] },
        { id: "derived/loop", sources: ["derived/loop"] },
      ] },
    ] as unknown as RunInfo[];
    expect([...runsBehind(runs, ["derived/twice"])].sort()).toEqual(["derived", "f1"]);
    expect([...runsBehind(runs, ["f2/x", "derived/loop"])].sort()).toEqual(["derived", "f2"]);
  });
});

import { timeDecimals } from "./values";
describe("timeDecimals", () => {
  it("as many decimals as the finest sample step needs", () => {
    const r = (samples: number, end: number, format = "csv") => ({ id: "x", format, samples, start: 0, end }) as unknown as RunInfo;
    expect(timeDecimals([r(1000, 19.98)])).toBe(2);
    expect(timeDecimals([r(11, 10), r(10001, 10)])).toBe(3);
    expect(timeDecimals([r(0, 0, "derived")])).toBe(3);
  });
});
