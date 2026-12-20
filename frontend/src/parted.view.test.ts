import { describe, expect, it } from "vitest";
import type { DivergenceResult, PartedSignal } from "./api";
import { nameMatcher, partedRequest, partedShown, partedSnapshot, partedSummary, partedViewOf, snapshotView, viewBlocks, viewFilter, viewFilters,
  withView, type DivergenceSettings, type PartedCase, type PartedSort } from "./parted";

/* P1 - P5: how an answer of *Where two runs parted* is looked at - the search, the orders, the quick filters, the one list
   the heat map and the table share, and that none of it is a new question. */

const row = (name: string, x: Partial<PartedSignal> = {}): PartedSignal => ({ name, idA: `a/${name}`, idB: `b/${name}`, t: 1, ...x });
const RANKED: PartedSignal[] = [
  row("ATT.Roll", { t: 2, group: 1, peak: { t: 2.5, d: -0.4, ratio: 40 }, atEnd: { d: 0.1, ratio: 0.5 }, stay: 0.9, by: "level", regime: "measured" }),
  row("ATT.Pitch", { t: 2.1, group: 1, peak: { t: 3, d: 2, ratio: 5 }, atEnd: { d: 2, ratio: 3 }, stay: 0.2, by: "spike", regime: "measured" }),
  row("GPS.Alt", { t: 1, peak: { t: 4, d: 7, ratio: 5 }, stay: 0.9, by: "level", regime: "noiseFree" }),
  row("attitude angle", { t: 3, pseudo: "attitude", of: ["ATT.Roll", "ATT.Pitch"] }),
  row("RCOU.C3", { t: 0.5, afterCascade: true, peak: { t: 1, d: -9, ratio: 1e9 }, atEnd: { d: 9, ratio: 1e9 }, by: "level", regime: "noiseFree" }),
];
const RES = { ranked: RANKED, already: [row("BARO.Alt")], same: [row("IMU.AccX"), row("IMU.AccY")],
  skipped: [{ name: "PARM.Gain", skip: "constantDiffers" }], nodata: ["XKF1.PN"], range: { kind: "whole", t0: 0, t1: 10, event: null, eventA: null } } as unknown as DivergenceResult;
const names = (xs: PartedSignal[]) => xs.map((x) => x.name);

describe("the search (P1)", () => {
  const m = (q: string) => names(RANKED.filter((x) => nameMatcher(q)(x.name)));
  it("empty: every name", () => {
    expect(m("")).toHaveLength(RANKED.length);
    expect(m("   ")).toHaveLength(RANKED.length);
    expect(m("*")).toHaveLength(RANKED.length);
  });
  it("any case", () => {
    expect(m("att.roll")).toEqual(["ATT.Roll"]);
    expect(m("ROLL")).toEqual(["ATT.Roll"]);
  });
  it("several words must all match (AND), in any order", () => {
    expect(m("att")).toEqual(["ATT.Roll", "ATT.Pitch", "attitude angle"]);
    expect(m("att pitch")).toEqual(["ATT.Pitch"]);
    expect(m("pitch att")).toEqual(["ATT.Pitch"]);
    expect(m("att yaw")).toEqual([]);
  });
  it("* stands for any characters (none included); the other characters are plain", () => {
    expect(m("a*e")).toEqual(["attitude angle"]);
    expect(m("g*alt")).toEqual(["GPS.Alt"]);
    expect(m("att*l")).toEqual(["ATT.Roll", "attitude angle"]);
    expect(m("t.r")).toEqual(["ATT.Roll"]);                  // "." is a dot, not any character
    expect(m("c(3")).toEqual([]);                            // nor a broken pattern
  });
  it("the full name, not the shortened one", () => {
    const long = `${"x".repeat(120)}.middle.${"y".repeat(120)}`;
    expect(nameMatcher("middle")(long)).toBe(true);
  });
});

describe("the orders (P2, P3)", () => {
  const order = (sort: PartedSort, rows = RANKED) => names(viewBlocks(rows, sort).flatMap((b) => b.rows));
  it("when (the default): earliest first, ties as one block - as today", () => {
    const b = viewBlocks(RANKED);
    expect(names(b.flatMap((x) => x.rows))).toEqual(["RCOU.C3", "GPS.Alt", "ATT.Roll", "ATT.Pitch", "attitude angle"]);
    expect(b.find((x) => x.rows.length === 2)?.group).toBe(1);
  });
  it("largest deviation from the threshold first; equal values by when they parted; no value last", () => {
    expect(order("peak")).toEqual(["RCOU.C3", "ATT.Roll", "GPS.Alt", "ATT.Pitch", "attitude angle"]);
  });
  it("deviation at the end, how long apart, |A - B|: rows without the value last", () => {
    expect(order("end")).toEqual(["RCOU.C3", "ATT.Pitch", "ATT.Roll", "GPS.Alt", "attitude angle"]);
    expect(order("stay")).toEqual(["GPS.Alt", "ATT.Roll", "ATT.Pitch", "RCOU.C3", "attitude angle"]);
    expect(order("diff")).toEqual(["RCOU.C3", "GPS.Alt", "ATT.Pitch", "ATT.Roll", "attitude angle"]);
  });
  it("by name: A to Z, any case, numbers as numbers", () => {
    expect(order("name", [row("b10"), row("B2"), row("a")])).toEqual(["a", "B2", "b10"]);
  });
  it("any order but when is flat: every row a block of its own", () => {
    for (const s of ["peak", "end", "stay", "diff", "name"] as PartedSort[]) expect(viewBlocks(RANKED, s).every((b) => b.rows.length === 1 && b.group === null)).toBe(true);
  });
  it("all values missing: by when, then by name", () => {
    expect(order("peak", [row("z", { t: 2 }), row("y", { t: 2 }), row("x", { t: 1 })])).toEqual(["x", "y", "z"]);
  });
});

describe("the quick filters (P4)", () => {
  const f = (v: Parameters<typeof viewFilter>[1]) => names(viewFilter(RANKED, v));
  it("still apart at the end: beyond its threshold at the end", () => expect(f({ endApart: true })).toEqual(["ATT.Pitch", "RCOU.C3"]));
  it("hide note rows: made by the server, consequences, after the cascade, copies", () => {
    expect(f({ noNotes: true })).toEqual(["ATT.Roll", "ATT.Pitch", "GPS.Alt"]);
    expect(viewFilter([row("c", { copy: true }), row("s", { artefact: "singular" })], { noNotes: true })).toEqual([]);
  });
  it("by rule, by regime, with the search: all must hold", () => {
    expect(f({ by: "level" })).toEqual(["ATT.Roll", "GPS.Alt", "RCOU.C3"]);
    expect(f({ regime: "noiseFree" })).toEqual(["GPS.Alt", "RCOU.C3"]);
    expect(f({ by: "level", regime: "measured", q: "att" })).toEqual(["ATT.Roll"]);
  });
  it("says when it filters", () => {
    expect(viewFilters({})).toBe(false);
    expect(viewFilters({ q: "  ", sort: "peak" })).toBe(false);
    expect(viewFilters({ q: "x" })).toBe(true);
    expect(viewFilters({ endApart: true })).toBe(true);
  });
});

describe("one list for the heat map and the table", () => {
  it("the rows ARE the blocks' rows, in their order, for every order and filter", () => {
    for (const sort of ["when", "peak", "end", "stay", "diff", "name"] as PartedSort[])
      for (const v of [{}, { q: "att" }, { noNotes: true }]) {
        const s = partedShown(RES, { ...v, sort });
        expect(s.rows).toEqual(s.blocks.flatMap((b) => b.rows));
        expect(s.total).toBe(RANKED.length);
      }
  });
  it("the search keeps the rest lists too; the quick filters only the ranking", () => {
    const s = partedShown(RES, { q: "alt" });
    expect(names(s.rows)).toEqual(["GPS.Alt"]);
    expect(names(s.already)).toEqual(["BARO.Alt"]);
    expect(s.same).toEqual([]);
    expect(s.skipped).toEqual([]);
    expect(s.nodata).toEqual([]);
    const e = partedShown(RES, { endApart: true });
    expect(e.same).toHaveLength(2);
    expect(e.nodata).toEqual(["XKF1.PN"]);
  });
});

describe("the view is not the question (P5)", () => {
  const S: DivergenceSettings = { a: ["a"], b: ["b"], align: "start", range: "whole", scope: "all", floor: 0 };
  it("a view change keeps the settings - the same object, so the same request: nothing is asked again", () => {
    const pc: PartedCase = { settings: S };
    const v1 = withView(pc, { q: "att", sort: "peak", endApart: true });
    const v2 = withView(v1, { by: "level", regime: "measured", noNotes: true, q: "" });
    expect(v1.settings).toBe(S);
    expect(v2.settings).toBe(S);
    const key = (c: PartedCase) => JSON.stringify(partedRequest(c.settings, [], 400));
    expect(key(v1)).toBe(key(pc));
    expect(key(v2)).toBe(key(pc));
    expect(JSON.stringify(partedRequest(S, [], 400))).not.toMatch(/sort|endApart|noNotes|regime|"q"/);
    expect(v2.view).toEqual({ sort: "peak", endApart: true, noNotes: true, by: "level", regime: "measured" });
  });
  it("the defaults are not written: an empty search, the order by when, filters off", () => {
    expect(withView({ settings: S }, { q: "", sort: "when", endApart: false }).view).toEqual({});
  });
});

describe("the view in a saved case (P5)", () => {
  const S: DivergenceSettings = { a: ["a"], b: ["b"], align: "start", range: "whole", scope: "all", floor: 0 };
  const full = { ...RES, same: [], already: [], skipped: [], nodata: [], inputs: [] } as unknown as DivergenceResult;
  it("round trip: the snapshot keeps the view, and gives it back", () => {
    const view = { q: "att*", sort: "end" as const, noNotes: true, by: "level" };
    const snap = partedSnapshot(partedSummary(full), S, [], full, view);
    expect(snapshotView(JSON.parse(JSON.stringify(snap)))).toEqual(view);
    expect(snap.n).toBe(RANKED.length);                     // the rest of the snapshot as before
  });
  it("an old snapshot (no view), a default view, no snapshot: the defaults", () => {
    const old = partedSnapshot(partedSummary(full), S, [], full);
    expect((old.detail as Record<string, unknown>).view).toBeUndefined();
    expect(snapshotView(old)).toEqual({});
    expect((partedSnapshot(partedSummary(full), S, [], full, {}).detail as Record<string, unknown>).view).toBeUndefined();
    expect(snapshotView(undefined)).toEqual({});
    expect(snapshotView({ at: 0, n: 0, top: [], detail: "a string, from somewhere else" })).toEqual({});
  });
  it("a saved view from a later version: the known fields of the known kinds kept, the rest dropped", () => {
    expect(partedViewOf({ q: "x", sort: "loudest", endApart: "yes", by: 3, regime: "measured", later: 1 })).toEqual({ q: "x", regime: "measured" });
  });
});
