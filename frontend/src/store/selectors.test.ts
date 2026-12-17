/* FINB: a plot's number in the Inspector stays right when a recording is hidden (shownPlot hands out a copy). */
import { describe, expect, it } from "vitest";
import { plotNumber, shownPlot } from "./selectors";
import type { RunInfo } from "../api";
import type { Plot } from "./model";

describe("FINB: plotNumber", () => {
  it("finds a plot copied by shownPlot (indexOf gave -1: 'Plot 0')", () => {
    const runs = [{ id: "a", name: "a.csv", signals: [{ id: "a/x", name: "x" }] }, { id: "b", name: "b.csv", signals: [{ id: "b/x", name: "x" }] }] as unknown as RunInfo[];
    const p1 = { id: "p1", signals: [{ sig: "a/x" }] } as unknown as Plot;
    const p2 = { id: "p2", signals: [{ sig: "a/x" }, { sig: "b/x" }] } as unknown as Plot;
    const tab = { plots: [p1, p2] };
    const shown = shownPlot(p2, runs, ["b"]);
    expect(shown).not.toBe(p2);
    expect(tab.plots.indexOf(shown)).toBe(-1);
    expect(plotNumber(tab, shown)).toBe(2);
    expect(plotNumber(tab, p1)).toBe(1);
  });
});
