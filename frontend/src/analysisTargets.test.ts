// IV2 (owner, 2026-12-17): What changed? chooses locally - a recording, or ONE file of a joined recording (links and
// groups untouched) - and its one button says why it cannot run.
import { beforeEach, describe, expect, test } from "vitest";
import type { RunInfo, SignalInfo } from "./api";
import { analysisTargets, apart, homeFile, inTarget, memberSignal, signalInTarget } from "./recordings";
import { whatChangedReady } from "./investigation";
import { initialWorkspace, type CursorState } from "./store";
import { reset, run } from "./test/fixtures";

const made = (name: string, sources: string[]): SignalInfo => ({ id: `derived/${name}`, name, op: "formula", sources, params: {} } as SignalInfo);
const runs = [
  run("a", ["lat", "Roll"]), run("b", ["lat", "Fix"]), run("c", ["Roll"]),
  run("g", ["6dof.lat", "Roll", "nav.lat", "Fix"], { format: "group", group: { members: ["a", "b"], labels: ["6dof", "nav"] }, tag: "A" }),
  run("derived", [], { format: "derived", signals: [
    made("ofA", ["g/Roll"]),                     // a joined recording's link to a's Roll: of file a
    made("ofAB", ["a/Roll", "b/Fix"]),           // two files of one joined recording: of the recording, of no file
    made("ofC", ["c/Roll"]),
  ] }),
] as RunInfo[];

describe("what an analysis can look at", () => {
  test("each recording, and under a joined one each of its files", () => {
    const ts = analysisTargets(runs);
    expect(ts.map((x) => [x.id, x.of ?? ""])).toEqual([["c", ""], ["g", ""], ["a", "g"], ["b", "g"]]);
    const a = ts.find((x) => x.id === "a")!;
    expect(a.runIds).toEqual(["a"]);                       // a file alone: its own run id only
    expect(ts.find((x) => x.id === "g")!.runIds).toEqual(["g", "a", "b"]);
  });

  test("a joined recording's link followed to its file", () => {
    expect(memberSignal(runs, "g/Roll")).toBe("a/Roll");
    expect(memberSignal(runs, "g/nav.lat")).toBe("b/lat");
    expect(memberSignal(runs, "g/6dof.lat")).toBe("a/lat");
    expect(memberSignal(runs, "c/Roll")).toBe("c/Roll");
    expect(homeFile(runs, "g/Fix")).toBe("b");
    expect(homeFile(runs, "derived/ofA")).toBe("a");
    expect(homeFile(runs, "derived/ofAB")).toBeNull();
  });

  test("a file's signals only; the whole recording's every one", () => {
    const ts = analysisTargets(runs), T = (id: string) => ts.find((x) => x.id === id)!;
    expect(["g/Roll", "a/lat", "b/Fix", "c/Roll", "derived/ofA", "derived/ofAB"].filter((id) => inTarget(runs, T("a"), id)))
      .toEqual(["g/Roll", "a/lat", "derived/ofA"]);
    expect(["g/Roll", "a/lat", "b/Fix", "c/Roll", "derived/ofA", "derived/ofAB"].filter((id) => inTarget(runs, T("g"), id)))
      .toEqual(["g/Roll", "a/lat", "b/Fix", "derived/ofA", "derived/ofAB"]);
    expect(signalInTarget(runs, T("a"), "g/Roll")).toBe("a/Roll");          // the event's signal as the file names it
    expect(signalInTarget(runs, T("b"), "g/Roll")).toBeNull();
    expect(signalInTarget(runs, T("g"), "b/lat")).toBe("g/nav.lat");
  });

  test("Compare with: another file of the same joined recording, never one sharing a file", () => {
    const ts = analysisTargets(runs), T = (id: string) => ts.find((x) => x.id === id)!;
    expect(ts.filter((x) => apart(x, T("a"))).map((x) => x.id)).toEqual(["c", "b"]);
    expect(ts.filter((x) => apart(x, T("g"))).map((x) => x.id)).toEqual(["c"]);
  });
});

describe("the one What changed? button", () => {
  beforeEach(() => reset([run("a", ["Roll"])]));
  const cur = (p: Partial<CursorState>): CursorState => ({ on: true, dual: true, t1: 1, t2: 2, ...p });
  const ws = () => { const w = initialWorkspace(); w.tabs[0].plots = [{ id: "p", title: "", signals: [] }]; return w; };

  test("runs on the span between the cursors, else says why", () => {
    const r = [run("a", ["Roll"])];
    expect(whatChangedReady({ cursor: cur({ t1: 2, t2: 1 }), whatChanged: null, ws: ws(), runs: r })).toEqual({ span: { a: 1, b: 2 } });
    expect(whatChangedReady({ cursor: cur({}), whatChanged: null, ws: ws(), runs: [] })).toEqual({ why: "wcWhyNoFiles" });
    expect(whatChangedReady({ cursor: cur({ dual: false }), whatChanged: null, ws: ws(), runs: r })).toEqual({ why: "wcWhyCursors" });
    expect(whatChangedReady({ cursor: cur({ t2: 1 }), whatChanged: null, ws: ws(), runs: r })).toEqual({ why: "wcWhyCursors" });
    expect(whatChangedReady({ cursor: cur({}), whatChanged: { a: 1, b: 2 }, ws: ws(), runs: r })).toEqual({ why: "wcWhyShown" });
    expect(whatChangedReady({ cursor: cur({}), whatChanged: { a: 1, b: 3 }, ws: ws(), runs: r })).toEqual({ span: { a: 1, b: 2 } });
    const xy = ws(); xy.tabs[0].plots[0].mode = "xy";
    expect(whatChangedReady({ cursor: cur({}), whatChanged: null, ws: xy, runs: r })).toEqual({ why: "wcWhyNotTime" });
  });
});
