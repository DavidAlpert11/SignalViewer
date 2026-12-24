import { describe, expect, it } from "vitest";
import { translate, type TFn } from "../i18n";
import { emptyQuestion } from "./model";
import type { Study } from "./state";
import { colLabel } from "./view";
import { goalsText } from "./coverage";

const tr = (lang: "en" | "he") => ((k, a) => translate(lang, k, a)) as TFn;
// every column the server adds of its own (svcore/sweep/evaluate.py answer)
const OWN = ["#goal", "#pareto", "#score", "#front", "#knee", "#robustHolds", "#robustSeen", "#robustGoal", "#partial", "#holds", "#complete", "#judged", "#covered", "#rank", "#runs", "#beside", "#set", "#group"];
const study = { question: emptyQuestion(), columns: [], view: { mode: "sets" }, answer: { counts: { rows: 6, sets: 3, combos: 2 }, conditions: [],
  sets: [...OWN.map((name) => ({ name, group: "result", values: [1, 2, 3] })), { name: "time", group: "output", agg: "mean", values: [1, 2, 3] }] } } as unknown as Study;

describe("a column's name on the screen", () => {
  it("is never the server's own name", () => {
    for (const lang of ["en", "he"] as const) for (const n of OWN) expect(colLabel(tr(lang), study, n), n).not.toMatch(/^#|^sw[A-Z]/);
  });
  it("says how an output was taken together, in the page's language", () => {
    expect(colLabel(tr("en"), study, "time")).toBe("time · mean");
    expect(colLabel(tr("he"), study, "time")).toBe("time · ממוצע");
  });
});

it("the best of several goals is told by each of them", () => {
  expect(goalsText({ params: {}, goal: 8.05, goals: [{ column: "fuel", value: 8.05 }, { column: "settle_time", value: 4.2 }] })).toBe("fuel 8.05, settle_time 4.2");
  expect(goalsText({ params: {}, goal: 8.05 })).toBe("8.05");
  expect(goalsText(null)).toBe("–");
});
