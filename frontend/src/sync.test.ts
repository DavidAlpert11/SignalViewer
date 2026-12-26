import { describe, expect, it } from "vitest";
import { linedUpAlready } from "./sync";
import type { Tab } from "./store";

const plot = (id: string, ...lines: [string, number?][]) => ({ id, signals: lines.map(([sig, tOffset]) => ({ sig, tOffset })) });
const tabs = (...plots: ReturnType<typeof plot>[]) => [{ plots }] as unknown as Tab[];

describe("WA-3: a file moved to line up with another", () => {
  it("the plots that show them lined up already give their own shift back", () => {
    // Where they parted: A drawn 1.7 s later; Align then moves B by -1.698
    const t = tabs(plot("p1", ["A/x", 1.7], ["B/x"]), plot("p2", ["A/y"], ["B/y"]));
    expect(linedUpAlready(t, "B", -1.698)).toEqual([{ plot: "p1", sig: "A/x" }]);
    expect(linedUpAlready(tabs(plot("p", ["A/x"], ["B/x", -1.7])), "B", -1.698)).toEqual([{ plot: "p", sig: "B/x" }]);
  });
  it("another shift of the user's stays", () => {
    expect(linedUpAlready(tabs(plot("p", ["A/x", 0.4], ["B/x"])), "B", -1.698)).toEqual([]);
    expect(linedUpAlready(tabs(plot("p", ["A/x", 1.7], ["B/x"])), "B", 1.7)).toEqual([]);   // the other way: not lined up
    expect(linedUpAlready(tabs(plot("p", ["B/x", 1.7])), "B", 1.7)).toEqual([]);
  });
});
