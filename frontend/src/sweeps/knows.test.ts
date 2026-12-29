import { describe, expect, it } from "vitest";
import { translate, type TFn } from "../i18n";
import { alikeSaid, barsOf, costSaid, isScore, ofGoal, rowsOf, togetherSaid, whyNoBars } from "./knows";
import type { Answer } from "./model";
import type { Knows, Study } from "./studyTypes";

const t: TFn = (k, v) => translate("en", k, v), he: TFn = (k, v) => translate("he", k, v);
const plain = (s: string) => s.replace(/[\u2066-\u2069]/g, "");
const knows = (over: object) => ({ matters: [], alike: null, costs: null, together: null, ...over }) as Knows;
const cost = { of: "temp <= 150", column: "temp", from: 150, to: 155, now: 3.4021, then: 3.1049, gain: 0.297, measured: false, sets: Array.from({ length: 6 }, (_, i) => ({ x: i })) };

describe("what the estimates know (FIN-1)", () => {
  it("draws the parameters that do something and names the others", () => {
    expect(barsOf([{ name: "a", part: 0.7 }, { name: "b", part: 0.29 }, { name: "c", part: 0.01 }])).toEqual({ bars: [{ name: "a", part: 0.7 }, { name: "b", part: 0.29 }], rest: ["c"] });
    expect(whyNoBars(t, "few")).toBe("Not enough runs yet to say which parameter matters.");
    expect(whyNoBars(t, "weak")).toBe("The runs do not show which parameter matters.");
  });
  it("says how many cannot be told from the best", () => {
    const a = (count: number) => knows({ alike: { values: {}, goal: 4.05, error: 0.1, of: 9, count, others: [] } });
    expect(plain(alikeSaid(t, "en", a(6)))).toBe("4.05, and 6 others cannot be told from it.");
    expect(plain(alikeSaid(t, "en", a(1)))).toBe("4.05, and 1 other cannot be told from it.");
    expect(plain(alikeSaid(t, "en", a(0)))).toContain("better than the others by more");
    expect(alikeSaid(t, "en", knows({}))).toBe("");
    const score = { ...a(6), matters: [{ of: "#score", by: [], why: null }] } as Knows;                    // several results weighed into one: under its own name
    expect(isScore(score) && !isScore(a(6))).toBe(true);
    expect(["#goal", "#score", "cost", "temp <= 150"].map(ofGoal)).toEqual([true, true, false, false]);
    expect(plain(alikeSaid(t, "en", score))).toBe("The score 4.05, and 6 others cannot be told from it.");
    expect(plain(alikeSaid(he, "he", score))).toMatch(/^הציון 4\.05, /);
  });
  it("says what a limit costs, in as many digits as show it", () => {
    expect(plain(costSaid(t, "en", knows({ costs: cost }), "cost"))).toBe("Loosening temp from 150 to 155 is expected to give cost 3.1 instead of 3.4 (an estimate; 6 combinations to check).");
    expect(plain(costSaid(t, "en", knows({ costs: { ...cost, now: 24.92, then: 24.8, gain: 0.12 } }), "cost"))).toContain("24.8 instead of 24.92");
    expect(plain(costSaid(t, "en", knows({ costs: { ...cost, measured: true, sets: [] } }), "cost"))).toContain("there is cost 3.1 already, instead of 3.4");
    expect(plain(costSaid(he, "he", knows({ costs: cost }), "cost"))).toContain("150");
  });
  it("says two that matter together", () => {
    expect(plain(togetherSaid(t, knows({ together: { a: "power", b: "gear", part: 0.4, only: true } }), "cost"))).toBe("power matters only together with gear.");
    expect(plain(togetherSaid(t, knows({ together: { a: "power", b: "gear", part: 0.4, only: false } }), "cost"))).toBe("How much power changes cost depends on gear.");
  });
  it("finds the rows of the answer by their values: floats of 32 bits, a word, the table's own names", () => {
    const a = { sets: [{ name: "kp_own", kind: "num", values: new Float32Array([1.44, 2, 1.44]) }, { name: "mode", kind: "cat", labels: ["soft", "hard"], values: new Float32Array([0, 1, 1]) }] } as unknown as Answer;
    const file = { tables: [{ id: "T1", rename: { kp_own: "kp" } }] } as unknown as Study;
    expect(rowsOf(a, file, "T1", [{ kp: 1.44, mode: "hard" }, { kp: 2, mode: "hard" }])).toEqual([1, 2]);
    expect(rowsOf(a, file, "T1", [{ other: 1 }])).toEqual([]);
  });
});
