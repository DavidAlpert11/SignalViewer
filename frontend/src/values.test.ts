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

import { cursorDecimals, cursorTime, cursorTimeText, timeDecimals } from "./values";
describe("RW-1.9: one text for a cursor's time", () => {
  const r = (samples: number, end: number) => ({ id: "x", format: "csv", samples, start: 0, end }) as unknown as RunInfo;
  it("one decimal finer than the sample step, the same in every place", () => {
    const dec = cursorDecimals([r(6000, 59.99)]);                 // 0.01 s
    expect(dec).toBe(3);
    expect(cursorTimeText(29.995, dec)).toBe("29.995");           // never "30" in one place and "29.995" in another
    expect(cursorTimeText(230.1081111, dec)).toBe("230.108");     // a drag's float noise goes
    expect(cursorTimeText(30, dec)).toBe("30");
    expect(cursorTimeText(30, dec, true)).toBe("30.000");         // the timeline: a fixed width while it plays
    expect(cursorTime(29.9951, dec)).toBe(29.995);
  });
  it("an epoch time keeps its digits; nothing to write is a dash", () => {
    expect(cursorTimeText(1702912345.25, 3)).toBe("15:12:25.25");          // WA-1: as its axis writes it
    expect(cursorTimeText(1702912345.25, 3, true)).toBe("15:12:25.250");
    expect(cursorTimeText(1702912340, 3)).toBe("15:12:20");                 // the seconds' own zero stays
    expect(cursorTimeText(1702911600, 0)).toBe("15:00:00");
    expect(cursorTimeText(null, 3)).toBe("—");
    expect(cursorDecimals([r(10000001, 10)])).toBe(6);
  });
});

describe("timeDecimals", () => {
  it("as many decimals as the finest sample step needs", () => {
    const r = (samples: number, end: number, format = "csv") => ({ id: "x", format, samples, start: 0, end }) as unknown as RunInfo;
    expect(timeDecimals([r(1000, 19.98)])).toBe(2);
    expect(timeDecimals([r(11, 10), r(10001, 10)])).toBe(3);
    expect(timeDecimals([r(0, 0, "derived")])).toBe(3);
  });
});
