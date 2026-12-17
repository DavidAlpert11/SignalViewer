import { describe, expect, it } from "vitest";
import { isChosen, nextPoints, perPointLocal, pointsFor, scenarioSettings, setScenarios, toggleChosen } from "./scenarioChoice";
import { planColumns, rangeOf, readiness, setEnvelope, setPlanRole } from "./setup";
import type { ScenarioInfo, Study } from "./studyTypes";

/* SC: how each proposed point meets the scenarios - the setting (absent: every scenario), its edits written only when
   they differ from the default, the counts said before running, a continuous scenario typed `range lo:hi`. */

const base = (): Study => ({
  version: 1, name: "s", tables: [{ id: "T1", name: "T1", paths: [], roles: { wind: "scenario", case: "scenario" } }],
  shared: [{ name: "a" }], search: { params: { a: { min: 0, max: 4, step: 1 } } },
  start: { grid: 3, scenarios: { T1: { wind: [0, 5, 10], case: ["nominal", "failure"] } } }, next: { batch: 8 },
} as Study);

describe("SC: the Scenarios setting", () => {
  it("absent: every scenario for each point - and back to it, the key leaves the file", () => {
    const s = base();
    expect(scenarioSettings(s).mode).toBe("all");
    expect(scenarioSettings(s).draws).toBe(4);
    const sampled = setScenarios(s, { mode: "sample" });
    expect(sampled.next?.scenarios).toEqual({ mode: "sample" });
    expect(setScenarios(sampled, { mode: "all" }).next).toEqual({ batch: 8 });
  });
  it("chosen values: ticked off one by one, never all off; all ticked again: no choice kept", () => {
    let s = toggleChosen(base(), "T1", "wind", 5, [0, 5, 10]);
    expect(s.next?.scenarios).toEqual({ mode: "chosen", chosen: { T1: { wind: [0, 10] } } });
    s = toggleChosen(s, "T1", "wind", 0, [0, 5, 10]);
    expect(toggleChosen(s, "T1", "wind", 10, [0, 5, 10])).toBe(s);           // the last value stays
    s = toggleChosen(toggleChosen(s, "T1", "wind", 0, [0, 5, 10]), "T1", "wind", 5, [0, 5, 10]);
    expect(s.next?.scenarios).toEqual({ mode: "chosen" });
    const info = { tables: [{ table: "T1", columns: [{ name: "wind", values: [0, 5, 10], chosen: [0, 10], continuous: null }] }] } as unknown as ScenarioInfo;
    expect([0, 5, 10].map((v) => isChosen(info, "T1", "wind", v))).toEqual([true, false, true]);
  });
  it("the runs one point costs, as the server counts them, and round 1's runs follow", () => {
    expect(perPointLocal(base())).toBe(6);
    expect(perPointLocal(setScenarios(base(), { mode: "sample" }))).toBe(1);
    expect(perPointLocal(toggleChosen(base(), "T1", "wind", 5, [0, 5, 10]))).toBe(4);
    const r = readiness(base());
    expect([r.sets, r.combos, r.runs]).toEqual([3, 6, 18]);
    expect(readiness(setScenarios(base(), { mode: "sample" })).runs).toBe(3);
  });
  it("how many points the next round proposes, and a budget of runs as points", () => {
    const s = base();
    expect(nextPoints(s, 9, true)).toBe(9);
    expect(nextPoints(s, null, false)).toBe(8);                                 // near the best: the batch
    expect(nextPoints({ ...s, next: { strategy: "pool", pick: { how: "first", n: 5 } } }, null, false)).toBe(5);
    expect(nextPoints({ ...s, next: { strategy: "genetic", genetic: { population: 12 } } }, null, false)).toBe(12);
    expect(nextPoints({ ...s, next: { strategy: "manual" } }, null, false)).toBeNull();
    expect(pointsFor(48, 6)).toBe(8);
    expect(pointsFor(50, 6)).toBe(8);
  });
});

describe("SC: a continuous scenario in Columns", () => {
  it("typed `range lo:hi`: start.ranges, not a list; drawn per point; back to a list", () => {
    expect(rangeOf("range 0:12")).toEqual([0, 12]);
    expect(rangeOf("RANGE 5 : -1")).toEqual([-1, 5]);
    expect(rangeOf("0:12")).toBeNull();                                         // a list as always (step 1)
    let s = setPlanRole(base(), "gust", "hold");
    s = setEnvelope(s, "gust", "range 0:12");
    expect(s.start?.ranges).toEqual({ T1: { gust: [0, 12] } });
    expect(s.start?.scenarios?.T1.gust).toBeUndefined();
    expect(planColumns(s).find((c) => c.name === "gust")).toMatchObject({ role: "hold", text: "range 0:12", count: null });
    expect(perPointLocal(s)).toBe(6 * 4);                                       // 6 combinations x 4 common draws
    expect(perPointLocal(setScenarios(s, { draws: 2 }))).toBe(12);
    s = setEnvelope(s, "gust", "1, 2");
    expect(s.start?.ranges).toBeUndefined();
    expect(s.start?.scenarios?.T1.gust).toEqual([1, 2]);
  });
});
