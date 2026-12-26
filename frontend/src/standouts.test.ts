import { describe, expect, it } from "vitest";
import type { RunOverview, Standouts } from "./api";
import type { Cause } from "./quality";
import { dataNotes, holeOf, quietEvents } from "./standouts";

const flag = (kind: string, signal: string, a: number, b = a, event?: number) => ({ kind, signal, a, b, ...(event === undefined ? {} : { event }) }) as RunOverview["flags"][0];
const item = (id: string, kind: string, t0: number | null, t1: number | null): Standouts["items"][0] => ({ id, kind, text: id, short: id, t0, t1, at: t0, spans: t0 === null ? [] : [[t0, t1 ?? t0]], signals: [], also: [], stage: "" });
const cause = (kinds: string[], at: number | null): Cause => ({ lines: ["x"], names: ["A"], kinds, at, end: null });

/** GEN: one list is counted; what else was seen has its own name */
describe("what stands out, and what else was seen", () => {
  const flags = [flag("saturated", "A", 1, 2), flag("spike", "B", 5, 5, 7), flag("spike", "C", 5, 5, 7), flag("gap", "", 45, 48)];
  it("a flag the list says is no short event; several signals at one moment are one", () => {
    const list: Standouts = { n: 1, items: [item("gap:", "gap", 45, 48)], flags: [3] };
    const q = quietEvents(list, flags);
    expect(q.map((x) => [x.f.signal, x.with])).toEqual([["A", []], ["B", ["C"]]]);
    expect(quietEvents(list, flags, new Set([0]))).toHaveLength(1);
  });
  it("a hole in the data the list says is that item, not a note as well; other notes on the data stay", () => {
    const list: Standouts = { n: 1, items: [item("missing:gps", "missing", 45, 48)], flags: [] };
    const hole = cause(["gaps"], 40), back = cause(["backwards"], null);
    expect(holeOf(list, hole, 5)?.id).toBe("missing:gps");
    expect(dataNotes(list, [hole, back], 5)).toEqual([back]);
    expect(dataNotes(list, [hole], 0)).toEqual([hole]);
  });
  it("the list could not be read: nothing is counted, nothing is hidden", () => {
    expect(quietEvents(null, flags)).toHaveLength(3);
    expect(dataNotes(null, [cause(["gaps"], 1)])).toHaveLength(1);
  });
});
