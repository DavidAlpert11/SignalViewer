// ANB F13: *Add the same signal from ▸ <recording>* on a chip - which recordings are offered, B's line beside A's,
// coloured by recording by itself, one Undo; ANB F8: X-Y of two lines in a new plot.
import { beforeEach, describe, expect, it } from "vitest";
import type { RunInfo } from "./api";
import { actions, activeTab, TRACE_COLORS, useApp } from "./store";
import { sameFrom } from "./peers";
import { reset, run } from "./test/fixtures";

const A = TRACE_COLORS[0], B = TRACE_COLORS[1], C = TRACE_COLORS[2];
const runs = [
  run("a", ["Roll [deg]", "Pitch"], { tag: "A", color: A }),
  run("b", ["Roll [deg]", "Pitch"], { tag: "B", color: B }),
  run("c", ["Roll"], { tag: "C", color: C }),            // the same name without its unit
] as RunInfo[];
const plot = () => activeTab(useApp.getState().ws).plots[activeTab(useApp.getState().ws).active];

beforeEach(() => reset(runs));

describe("ANB F13: the same signal from another recording", () => {
  it("offers the other recordings that have it (by name, or by name without unit), not its own", () => {
    const got = sameFrom(runs, ["a/Roll [deg]"]);
    expect(got.map((x) => x.rec.id)).toEqual(["b", "c"]);
    expect(got.map((x) => x.pairs)).toEqual([[["a/Roll [deg]", "b/Roll [deg]"]], [["a/Roll [deg]", "c/Roll"]]]);
    expect(sameFrom(runs, ["a/Pitch"]).map((x) => x.rec.id)).toEqual(["b"]);
    expect(sameFrom(runs, ["a/Pitch"], ["b/Pitch"])).toEqual([]);          // already in the plot
  });

  it("several chips: all of them, beside their own lines, coloured by recording, one Undo", () => {
    actions.addSignals(["a/Roll [deg]", "a/Pitch"]);
    const p = plot();
    const n = useApp.getState().past.length;
    const [{ pairs }] = sameFrom(runs, ["a/Roll [deg]", "a/Pitch"]).filter((x) => x.rec.id === "b");
    actions.addSameFrom(p.id, pairs);
    expect(useApp.getState().past.length).toBe(n + 1);
    expect(plot().signals.map((s) => s.sig)).toEqual(["a/Roll [deg]", "b/Roll [deg]", "a/Pitch", "b/Pitch"]);
    expect(plot().signals.map((s) => s.color)).toEqual([A, B, A, B]);
    useApp.getState().undo();
    expect(plot().signals.map((s) => s.sig)).toEqual(["a/Roll [deg]", "a/Pitch"]);
  });
});

describe("ANB F8: X-Y of the two picked lines", () => {
  it("a new X-Y plot, the first line its X", () => {
    actions.addSignalsToOneNewPlot(["a/Roll [deg]", "a/Pitch"], "xy");
    expect(plot().mode).toBe("xy");
    expect(plot().xSignal).toBe("a/Roll [deg]");
    expect(plot().signals.map((s) => s.sig)).toEqual(["a/Pitch"]);
  });
});
