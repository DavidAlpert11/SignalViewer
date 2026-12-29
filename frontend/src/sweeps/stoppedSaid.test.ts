import { describe, expect, it } from "vitest";
import { translate, type TFn } from "../i18n";
import type { Conclusion } from "./conclusion";
import { betterSaid, betterThanMine, stoppedSaid } from "./stoppedSaid";
import type { LoopProgress } from "./studyTypes";

const t: TFn = (k, v) => translate("en", k, v);
const plain = (s: string) => s.replace(/[\u2066-\u2069]/g, "");
const loop = (state: string, bests: number[], more: Partial<LoopProgress> = {}) =>
  ({ state, running: false, round: bests.length, points: bests.map((best, i) => ({ round: i + 1, runs: 8, best, gap_pct: null })), ...more }) as unknown as LoopProgress;
const chose = (now: number, then: number, code = "chosen_beaten") =>
  ({ chosen: { said: { code, args: {}, text: "" }, now: { goal: now }, beaten_by: { values: { kp: 1.35 }, goal: then, set: 3 } } }) as unknown as Conclusion;

describe("why the rounds stopped (RES-1 A4)", () => {
  it("says the round and how many brought nothing better", () => {
    expect(plain(stoppedSaid(t, loop("converged", [9, 6, 5, 5, 5])))).toBe("Stopped after round 5: 2 rounds with nothing better.");
  });
  it("says each other end by its own words, and nothing while a round runs or before an end", () => {
    expect(plain(stoppedSaid(t, loop("max_rounds", [9, 6])))).toBe("Stopped after round 2: its rounds are done.");
    // the whole front of several goals: it stopped growing, and by how much
    const along = (by: number) => { const p = loop("converged", [9, 6, 5, 4]); p.points[3].front = { n: 5, grew: 2, by }; return plain(stoppedSaid(t, p)); };
    expect(along(0.004)).toBe("Stopped after round 4: the front stopped growing (2 rounds added 0.4 %).");
    expect(along(0)).toBe("Stopped after round 4: the front stopped growing (2 rounds added nothing).");
    expect(stoppedSaid(t, loop("stopped", [9]))).toBe("");
    expect(stoppedSaid(t, loop("converged", [9], { running: true }))).toBe("");
    expect(stoppedSaid(t, null)).toBe("");
  });
});

describe("a better one than the choice (RES-1 A4)", () => {
  it("says both numbers and by how much", () => {
    expect(plain(betterSaid(t, "en", chose(6.243, 5.036)))).toBe("A better one than your choice was found: 5.036 instead of 6.243 (−19 %)");
  });
  it("says nothing while the choice stands", () => {
    expect(betterSaid(t, "en", chose(6, 5, "chosen_stands"))).toBe("");
    expect(betterThanMine(null)).toBeNull();
  });
});
