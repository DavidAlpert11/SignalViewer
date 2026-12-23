import { describe, expect, it } from "vitest";
import { flowGo, flowStep, flowSteps, hasRun, type FlowAt } from "./flow";
import type { Step } from "./model";

const table = (step: Step) => ({ step, center: "lines" as const });
const at = (p: Partial<FlowAt>): FlowAt => ({ part: "table", table: null, common: false, systems: 0, ...p });

describe("one way through a study (PLAN 2026-11-16 §7a)", () => {
  it("reads one step from a table's view and from the study file's part", () => {
    expect(flowStep(at({ table: table("raw") }))).toBe("data");
    expect(flowStep(at({ table: table("clean") }))).toBe("columns");          // an old study's step
    expect(flowStep(at({ table: table("goals") }))).toBe("columns");         // a step of its own once (SM-E17)
    expect(flowStep(at({ table: table("report") }))).toBe("results");
    expect(flowStep(at({ table: { step: "results", center: "next" } }))).toBe("next");   // saved on the old Next runs tab
    expect(flowStep(at({ part: "setup", table: table("results") }))).toBe("columns");   // EV0b: the definition is Columns
    expect(flowStep(at({ part: "data", common: true, systems: 3 }))).toBe("data");
    expect(flowStep(at({ part: "results", common: true }))).toBe("results");
    expect(flowStep(at({ part: "run", table: table("results") }))).toBe("next");
    expect(flowStep(at({ part: "", common: true, systems: 3 }))).toBe("results");
    expect(flowStep(at({ part: "", common: true, systems: 1 }))).toBe("data");     // started from nothing
  });

  it("opens every step of a study file before it has data (EV0b), none without a study", () => {
    const fileOnly = at({ part: "setup", common: true, systems: 1 });
    expect(flowGo(fileOnly, "data")).toEqual({ part: "data" });
    expect(flowGo(fileOnly, "columns")).toEqual({ part: "setup" });
    expect(flowGo(fileOnly, "results")).toEqual({ part: "results" });
    expect(flowGo(fileOnly, "next")).toEqual({ part: "run" });
    expect(flowGo(at({ part: "" }), "columns")).toBeNull();
    expect(flowGo(at({ part: "", common: true, systems: 2 }), "results")).toEqual({ part: "together" });
    expect(flowGo(at({ table: table("results") }), "data")).toEqual({ part: "table", view: { step: "raw" } });
  });

  it("keeps a table's Next runs in its own view (saved with it), and leaves it for the results", () => {
    const t = at({ table: table("goals") });
    expect(flowGo(t, "next")).toEqual({ part: "table", view: { step: "results", center: "next" } });
    const next = at({ table: { step: "results", center: "next" } });
    expect(flowGo(next, "results")).toEqual({ part: "table", view: { step: "results", center: "lines" } });
  });

  it("a study: Columns, Run, Data, Results; a ready table has Run only once it was asked for, or saved on it", () => {
    expect(flowSteps(true)).toEqual(["columns", "next", "data", "results"]);
    expect(flowSteps(false)).toEqual(["columns", "data", "results"]);
    const table = { recordings: false, study: false, ready: false, part: "" as const, view: { center: "lines" as const } };
    expect(hasRun(table)).toBe(false);
    expect(hasRun({ ...table, view: { center: "lines", runStep: true } })).toBe(true);
    expect(hasRun({ ...table, view: { center: "next" } })).toBe(true);                // saved on Next runs: opens there
    expect(hasRun({ ...table, study: true })).toBe(true);
    expect(hasRun({ ...table, study: true, ready: true })).toBe(false);                 // a definition filled in from a table
    expect(hasRun({ ...table, study: true, recordings: true })).toBe(false);
  });
});
