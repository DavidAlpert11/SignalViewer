/* FIN-1 B1: the words of a comparison of studies - which is better is said only when it can be. */
import { describe, expect, it } from "vitest";
import { translate, type TFn } from "../i18n";
import { byFirstText, cellText, firstBestText, firstLimitText, limitText, rangeText, reportPiece, rowText, sameText, verdictText, whyTexts, type Compared, type Comparison, type Reason } from "./compareStudies";

const t: TFn = (k, v) => translate("en", k, v), he: TFn = (k, v) => translate("he", k, v);
const study = (name: string, goal: number | null, meets = true): Compared => ({ path: `/x/${name}.svstudy.json`, name, dirty: false, running: false, error: "", why: "", renamed: [], rounds: 1, runs: 16, tried: 8, meet: meets ? 6 : 0,
  best: goal === null ? null : { meets, values: { power: 20, gear: 1 }, goal, goal_name: "min cost", results: { temp: { lo: 120, hi: 125 }, cost: { lo: goal, hi: goal } }, runs: 2, incomplete: false,
    limits: [{ limit: "temp <= 135", column: "temp", met: meets, by: 10, value: meets ? 125 : 145, at: { wind: 5 } }] } });
const made = (over: Partial<Comparison> = {}, why: Record<string, Reason[]> = {}): Comparison => ({ studies: [study("slow", 3.4), study("fast", 3.1)], differs: [], same: ["program", "limits"], inputs: ["power", "gear"], results: ["temp", "cost"],
  limits: ["temp <= 135"], verdict: { first: 0, compared: [0, 1], why, better: 1, equal: false, by: 0.3 }, by_first: null, picture: { params: {}, why: "", goal: "min cost", not_drawn: [0, 0] }, ...over });

describe("which is better", () => {
  it("is said with both numbers", () => expect(verdictText(t, made())).toBe("B (fast) gave the better answer: min cost: A 3.4, B 3.1"));
  it("a study with no combination that meets the limits has no number in it", () => {
    const d = made({ studies: [study("slow", 3.4), study("fast", 9, false)], verdict: { first: 0, compared: [0, 1], why: {}, better: 0, equal: false, by: null } });
    expect(verdictText(t, d)).toBe("A (slow) is better: only it has a combination that meets the limits");
  });
  it("of three, the one that cannot be held against them is named", () => {
    const d = made({ studies: [study("slow", 3.4), study("fast", 3.1), study("hot", 2)] }, { 2: [{ code: "systems" }] });
    expect(verdictText(t, d)).toBe("B (fast) gave the better answer: min cost: A 3.4, B 3.1; C not compared with them:");
  });
  it("the same, none, only one that ran, none that ran", () => {
    const v = made().verdict;
    expect(verdictText(t, made({ verdict: { ...v, better: null, equal: true, by: 0 } }))).toBe("A, B reach the same: min cost = 3.4");
    expect(verdictText(t, made({ verdict: { ...v, better: null, by: null } }))).toMatch(/^No combination/);
    expect(verdictText(t, made({ studies: [study("slow", 3.4), { ...study("fast", null), tried: 0 }], verdict: { ...v, compared: [0], better: null } }))).toBe("Only A (slow) has results.");
    expect(verdictText(t, made({ verdict: { ...v, first: null, compared: [], better: null } }))).toMatch(/^No study/);
  });
  it("limits that differ: not said, why, and by the first one's", () => {
    const why = { 1: [{ code: "limits", limits: [{ name: "temp", side: "at_most", first: "<= 135", this: "<= 160", in_first: true, in_this: true }, { name: "noise", side: "at_most", first: null, this: "<= 3", in_first: false, in_this: true }] }] };
    const d = made({ verdict: { first: 0, compared: [0], why, better: null, equal: false, by: null },
      by_first: { compared: [0, 1], better: 0, equal: false, by: 0.2, sides: [{ missing: [], meets: true, same: true, limits: [], best: { values: { power: 20 }, goal: 3.4 } },
        { missing: [], meets: false, same: false, limits: [{ limit: "temp <= 135", column: "temp", met: false, by: 10, value: 145, at: null }], best: { values: { power: 30 }, goal: 3.6 } }] } });
    expect(verdictText(t, d)).toBe("Which is better cannot be said");
    expect(whyTexts(t, d, 1)).toEqual(["The limits differ: temp was allowed ≤ 135 in A and ≤ 160 in B", "Only B has a limit on noise: ≤ 3. A has none"]);
    expect(byFirstText(t, d)).toBe("By the limits of A, A (slow) is better: A 3.4, B 3.6");
    expect([firstLimitText(t, d, 0), firstLimitText(t, d, 1)]).toEqual(["meets them", "temp ≤ 135: broken, 145, over by 10"]);
    expect([firstBestText(t, d, 0), firstBestText(t, d, 1)]).toEqual(["the same", "power 30 (3.6)"]);
    expect(firstLimitText(t, { ...d, by_first: { ...d.by_first!, sides: [null, { missing: ["temp"] }] } }, 1)).toBe("no column temp");
  });
  it("every other reason is a sentence, in Hebrew too", () => {
    for (const r of [{ code: "goal", first: "min cost", this: "min mass" }, { code: "direction", first: "min cost", this: "max cost" }, { code: "no_goal", first: true }, { code: "no_goal", both: true }, { code: "systems" }, { code: "front" }, { code: "scaled" }, { code: "samples" },
      { code: "scenarios", name: "wind", first: "0, 5", this: "5, 10" }, { code: "judged", first: "worst", this: "mean" }] as Reason[])
      for (const f of [t, he]) { const [x] = whyTexts(f, made({}, { 1: [r] }), 1); expect(x.length).toBeGreaterThan(8); expect(x).not.toMatch(/stc|undefined|\{/); }
  });
});

describe("the cells", () => {
  it("a missing value, a word, a range, a limit", () => {
    expect([cellText(t, null), cellText(t, { text: "", code: "way_near" }), cellText(t, { text: "10, 20", code: "between" }), cellText(t, { text: "<= 150" })]).toEqual(["–", "by the limits and the goal", "10, 20, and between them", "≤ 150"]);
    expect([rangeText({ lo: 1, hi: 1 }), rangeText({ lo: 1, hi: 2 }), rangeText(undefined)]).toEqual(["1", "1 … 2", "–"]);
    expect([limitText(t, undefined), limitText(t, { limit: "x", column: null, met: true, by: null, value: null, at: null })]).toEqual(["no such limit", "met"]);
    expect([rowText(t, { group: "limits", key: "at_most", name: "temp", cells: [] }), sameText(t, made())]).toEqual(["temp: at most", "Nothing differs in: the program, the limits."]);
  });
  it("the report's piece: a table with a column for each study, a | in a command does not cut it", () => {
    const text = reportPiece(t, made({ differs: [{ group: "program", key: "program", name: "", cells: [{ text: "", words: ["a.exe", "|", "b"] }, null] }] }));
    expect(text).toContain("| Program | a.exe \\| b | – |");
    expect(text).toContain("|  | A (slow) | B (fast) |");
    expect(text).toContain("| temp ≤ 135 | met, 125, 10 inside | met, 125, 10 inside |");
    for (const l of text.split("\n").filter((x) => x.startsWith("|"))) expect(l.replace(/\\\|/g, "").split("|")).toHaveLength(5);
  });
});
describe("the report's piece in Hebrew", () => {
  it("holds a range and a limit in one piece each, read from left to right", () => {
    const d = made({ differs: [{ group: "limits", key: "at_most", name: "temp", cells: [{ text: "<= 120" }, { text: "<= 95" }] }] });
    const text = reportPiece(he, d);
    expect(text).toContain("\u2066120 … 125\u2069");
    expect(text).toContain("| \u2066≤ 120\u2069 | \u2066≤ 95\u2069 |");
    expect(text).toContain("\u2066temp ≤ 135\u2069");
    expect(reportPiece(t, d)).not.toMatch(/[\u2066-\u2069]/);
  });
});
