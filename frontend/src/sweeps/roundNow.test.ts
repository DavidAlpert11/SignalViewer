import { describe, expect, it } from "vitest";
import { translate } from "../i18n";
import type { TFn } from "../i18n";
import { atTime, before, howLong, nowLine } from "./roundNow";
import type { RoundNow } from "./studyTypes";

const t = ((k: Parameters<typeof translate>[1], v?: Record<string, string | number>) => translate("en", k, v)) as TFn;
const night: RoundNow = { round: 2, sent: 600, done: 212, failed: 0, running: 7, waiting: 381, known: true, paused: null, slow: [],
  estimate: { basis: "this_round", per_run_s: 2040, at_once: 7, left_s: 31 * 3600, ends_at: null } };

describe("how long a round takes (rule U4)", () => {
  it("before the button: how many at a time and how long, and nothing without a basis", () => {
    expect(before(t, { basis: "test_run", per_run_s: 2400, at_once: 7, left_s: 205_800, ends_at: null })).toBe("7 at a time: about 57 hours");
    expect(before(t, null)).toBe("");
    expect(before(t, { basis: "rounds", per_run_s: 5, at_once: 3, left_s: 12, ends_at: null })).toBe("");
  });
  it("while it runs: one line; what waits is not said to run", () => {
    expect(nowLine(t, night, "en")).toBe("212 of 600 done, 7 running, about 31 hours left");
    expect(nowLine(t, { ...night, known: false, running: 388, waiting: 0, estimate: null }, "en")).toBe("212 of 600 done, 388 running");
  });
  it("the time of day, with the day when it is not today", () => {
    const now = new Date(2026, 11, 23, 9, 0), at = (d: number) => new Date(2026, 11, d, 14, 0).getTime() / 1000;
    expect(atTime(at(23), "en", now)).toBe("14:00");
    expect(atTime(at(27), "en", now)).toContain("Sunday");
    expect(howLong(t, 45)).toBe("45 seconds");
  });
});
