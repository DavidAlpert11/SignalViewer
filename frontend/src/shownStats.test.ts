// ANA: the Inspector's numbers as drawn (B1 RMS with an offset, F5 times of min / max), 1/ΔT (F6), a typed time
// (F12) and jumps in the zoom history (B3)
import { beforeEach, expect, test } from "vitest";
import { freqOf, parseTimeText, sharedStem, shownStats } from "./shownStats";
import type { Stats } from "./api";
import { actions, activeTab, rangeKey, useApp } from "./store";
import { reset, run } from "./test/fixtures";

const ys = [1, 2, 3, 4, 10];
const mean = ys.reduce((a, b) => a + b, 0) / ys.length;
const rms = Math.sqrt(ys.reduce((a, b) => a + b * b, 0) / ys.length);
const std = Math.sqrt(ys.reduce((a, b) => a + (b - mean) ** 2, 0) / ys.length);
const st: Stats = { min: 1, max: 10, mean, rms, std, peak_to_peak: 9, samples: 5, duration: 4, t_min: 0, t_max: 4 };

test("B1: the RMS of a scaled and offset line is the RMS of what is drawn", () => {
  for (const [k, o] of [[1, 0], [2, 5], [-3, 7], [0.5, -20]] as const) {
    const drawn = ys.map((y) => y * k + o);
    const s = shownStats(st, k, o);
    expect(s.rms).toBeCloseTo(Math.sqrt(drawn.reduce((a, b) => a + b * b, 0) / drawn.length), 9);
    expect(s.mean).toBeCloseTo(drawn.reduce((a, b) => a + b, 0) / drawn.length, 9);
    expect(s.min).toBeCloseTo(Math.min(...drawn), 9);
    expect(s.max).toBeCloseTo(Math.max(...drawn), 9);
    expect(s.std).toBeCloseTo(std * Math.abs(k), 9);
    expect(s.p2p).toBeCloseTo(9 * Math.abs(k), 9);
  }
});

test("F5: a negative scale swaps the min and the max, and their times", () => {
  expect(shownStats(st, 1, 0)).toMatchObject({ tMin: 0, tMax: 4 });
  expect(shownStats(st, -1, 0)).toMatchObject({ min: -10, max: -1, tMin: 4, tMax: 0 });
});

test("F6: 1/ΔT, none when the cursors meet", () => {
  expect(freqOf(1, 1.25)).toBeCloseTo(4);
  expect(freqOf(2, 1.5)).toBeCloseTo(2);
  expect(freqOf(1, 1)).toBeNull();
  expect(freqOf(1, null)).toBeNull();
});

test("F12: a typed time", () => {
  expect(parseTimeText("12.5")).toBe(12.5);
  expect(parseTimeText(" 12.5s ")).toBe(12.5);
  expect(parseTimeText("12,5 sec")).toBe(12.5);
  expect(parseTimeText("-3")).toBe(-3);
  expect(parseTimeText("1e3")).toBe(1000);
  expect(parseTimeText("1:02.5")).toBe(62.5);
  expect(parseTimeText("1:02")).toBe(62);
  expect(parseTimeText("1:02:03.5")).toBe(3723.5);
  expect(parseTimeText("speed")).toBeNull();
  expect(parseTimeText("")).toBeNull();
  expect(parseTimeText("1:2:3:4")).toBeNull();
});

beforeEach(() => { reset([run("a", ["x"])]); });

test("B3: a jump (a stretch, a time) is a zoom step - Backspace brings the view before it back", () => {
  const tab = activeTab(useApp.getState().ws);
  const key = rangeKey(tab, tab.plots[0]);
  actions.setRange(key, [0, 10]);
  actions.showSpan(50, 60);
  expect(useApp.getState().ranges[key]).toEqual([45, 65]);
  actions.goToTime(100);
  expect(useApp.getState().ranges[key]).toEqual([90, 110]);
  actions.zoomBack();
  expect(useApp.getState().ranges[key]).toEqual([45, 65]);
  actions.zoomBack();
  expect(useApp.getState().ranges[key]).toEqual([0, 10]);
  actions.goToTime(5, "t2");                                 // inside the view: no step, only the second cursor
  expect(useApp.getState().cursor.t2).toBe(5);
  expect(useApp.getState().ranges[key]).toEqual([0, 10]);
});

test("F12: a clock recording's own time format", async () => {
  const { parseTimeFor, clockText } = await import("./shownStats");
  const day = Date.parse("2026-03-01T00:00:00Z") / 1000;
  const ext: [number, number] = [day + 10 * 3600, day + 26 * 3600];        // 10:00 to 02:00 the next day
  expect(parseTimeFor("10:42:07", ext)).toBe(day + 10 * 3600 + 42 * 60 + 7);
  expect(parseTimeFor("01:00", ext)).toBe(day + 25 * 3600);                 // after midnight: the next day
  expect(parseTimeFor("2026-03-01 11:00:00.5", ext)).toBe(day + 11 * 3600 + 0.5);
  expect(parseTimeFor("30", ext)).toBe(ext[0] + 30);                       // seconds from the start
  expect(parseTimeFor("1:02.5", [0, 100])).toBe(62.5);                    // not a clock: m:ss
  expect(clockText(day + 11 * 3600 + 0.5)).toBe("2026-03-01 11:00:00.5 UTC");
  expect(clockText(day + 11 * 3600)).toBe("2026-03-01 11:00:00 UTC");
});

test("UAT: the cursor table leaves out what the names share - up to a separator, never the whole name", () => {
    expect(sharedStem(["q_euler321.roll", "q_euler321.pitch", "q_euler321.yaw"])).toBe(11);
    expect(sharedStem(["ATT.Roll", "ATT.Pitch"])).toBe(4);
    expect(sharedStem(["Roll", "Pitch"])).toBe(0);
    expect(sharedStem(["CTUN.Alt"])).toBe(0);
    expect(sharedStem(["GPS[0].Spd", "GPS[0].Spd"])).toBe(7);         // one signal of two recordings: their tags tell them apart
});
