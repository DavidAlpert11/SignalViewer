// IV1 (owner, 2026-12-17): a made (derived) signal belongs to a recording when all its free - not pinned - sources are
// of that one recording (derived sources followed); it then follows the colour rule like the recording's own signals,
// is tagged like them in the quick operations, and pairs across recordings.
import { beforeEach, describe, expect, it } from "vitest";
import type { RunInfo, SignalInfo } from "./api";
import { homeFile, homeRecording, recordingOf } from "./recordings";
import { colorLines, recordingLook } from "./store/selectors";
import { initialWorkspace, TRACE_COLORS, type Plot, type PlotSignal } from "./store";
import { reset, run } from "./test/fixtures";
import { acrossRecordings } from "./quickOps";
import { quickLabels } from "./quickLabels";

const A = TRACE_COLORS[0], B = TRACE_COLORS[1];
const made = (name: string, sources: string[], params: Record<string, unknown> = {}): SignalInfo =>
  ({ id: `derived/${name}`, name, op: "vector", sources, params } as SignalInfo);
const runs = [
  run("sim", ["q0", "q1", "q2", "q3", "Roll"], { format: "mat", tag: "A", color: A }),
  run("flt", ["q0", "q1", "q2", "q3", "Roll"], { format: "bin", tag: "B", color: B }),
  run("n1", ["Fix"]), run("n2", ["Lat"]),
  run("g", ["Fix", "Lat"], { format: "group", group: { members: ["n1", "n2"], labels: ["n1", "n2"] }, tag: "C", color: TRACE_COLORS[2] }),
  run("derived", [], { format: "derived", signals: [
    made("e.roll", ["sim/q0", "sim/q1", "sim/q2", "sim/q3"]),
    made("e2.roll", ["flt/q0", "flt/q1", "flt/q2", "flt/q3"]),
    made("twice", ["derived/e.roll"]),                                   // made from a made signal
    made("diff", ["sim/Roll", "flt/Roll"]),                              // two recordings: none
    made("vsBase", ["sim/Roll", "flt/Roll"], { pinned: [1] }),           // B's pinned: A's
    made("joined", ["n1/Fix", "n2/Lat"]),                                // two files of one joined recording
  ] }),
] as RunInfo[];
const line = (sig: string): PlotSignal => ({ sig, color: "#0072B2", width: 2, scale: 1, offset: 0 });

beforeEach(() => reset(runs));

describe("homeRecording", () => {
  it("a data signal: its recording, as recordingOf", () => {
    expect(homeRecording(runs, "sim/Roll")).toBe("sim");
    expect(homeRecording(runs, "n1/Fix")).toBe("g");
  });
  it("a made signal: the one recording of its free sources, derived sources followed", () => {
    expect(recordingOf(runs, "derived/e.roll")).toBeNull();            // kept as it was for its other callers
    expect(homeRecording(runs, "derived/e.roll")).toBe("sim");
    expect(homeRecording(runs, "derived/e2.roll")).toBe("flt");
    expect(homeRecording(runs, "derived/twice")).toBe("sim");
    expect(homeRecording(runs, "derived/joined")).toBe("g");
    expect(homeRecording(runs, "derived/vsBase")).toBe("sim");          // the pinned source says nothing
    expect(homeRecording(runs, "derived/diff")).toBeNull();
    expect(homeRecording(runs, "derived/gone")).toBeNull();
  });
});

describe("the colour rule for made signals", () => {
  it("two recordings: a made signal takes its recording's colour and a style by name", () => {
    const p: Plot = { id: "p", title: "", signals: [line("sim/Roll"), line("flt/Roll"), line("derived/e.roll"), line("derived/e2.roll")] };
    colorLines(p, runs, initialWorkspace());
    expect(p.signals.map((s) => s.color)).toEqual([A, B, A, B]);
    expect(p.signals.every((s) => s.autoStyle)).toBe(true);
  });
  it("different signals of two recordings are not a comparison: each its own colour, none dotted (NC2-G)", () => {
    const p: Plot = { id: "p", title: "", signals: [line("derived/e.roll"), line("derived/twice"), line("derived/e2.roll")] };
    colorLines(p, runs, initialWorkspace());
    expect(new Set(p.signals.map((s) => s.color)).size).toBe(3);
    expect(p.signals.every((s) => s.autoStyle === undefined)).toBe(true);
    expect(recordingLook({ ...p, signals: p.signals }, runs, "sim", "#888")?.get("derived/e2.roll")).toEqual({ color: "#888", widthMul: 0.5 });
  });
  it("by recording by hand: the files' colours and a style by name, as in a comparison", () => {
    const p: Plot = { id: "p", title: "", byRecording: true, signals: [line("derived/e.roll"), line("derived/twice"), line("derived/e2.roll")] };
    colorLines(p, runs, initialWorkspace());
    expect(p.signals.map((s) => s.color)).toEqual([A, A, B]);
    expect(p.signals.map((s) => s.autoStyle)).toEqual(["solid", "dot", "dashdot"]);
  });
  it("one of no recording keeps its name's colour rule", () => {
    const p: Plot = { id: "p", title: "", signals: [line("sim/Roll"), line("flt/Roll"), line("derived/diff")] };
    colorLines(p, runs, initialWorkspace());
    expect(p.signals[2].color).not.toBe(A);
    expect(p.signals[2].color).not.toBe(B);
  });
});

describe("quick operations with made signals", () => {
  it("labels carry the recording's tag", () => {
    const lab = quickLabels(["derived/e.roll", "flt/Roll"], runs);
    expect(lab.get("derived/e.roll")).toBe("e.roll·A");
    expect(lab.get("flt/Roll")).toBe("Roll·B");
  });
  it("across recordings: a made signal is grouped with its recording; one of two recordings stops the pairing", () => {
    expect(acrossRecordings(["sim/Roll", "derived/e.roll", "flt/Roll", "derived/e2.roll"], runs)).toBeNull();   // not the same names
    expect(acrossRecordings(["sim/Roll", "derived/diff", "flt/Roll"], runs)).toBeNull();
  });
});

describe("homeRecording's cost (IV perf)", () => {
  it("each made signal's sources are read once per list of files, not once per path to it", () => {
    // made signals 12 levels deep, each of the two of the level below: 2^12 paths from the deepest to the files
    let reads = 0;
    const lattice: SignalInfo[] = [];
    const counted = (name: string, sources: string[]): SignalInfo => {
      const s = { id: `derived/${name}`, name, op: "add", params: {} } as SignalInfo;
      Object.defineProperty(s, "sources", { get: () => { reads++; return sources; }, enumerable: true });
      return s;
    };
    for (let L = 0; L < 12; L++) for (const k of [0, 1])
      lattice.push(counted(`m${L}_${k}`, L === 0 ? [`sim/q${k}`] : [`derived/m${L - 1}_0`, `derived/m${L - 1}_1`]));
    const many = [...runs.filter((r) => r.format !== "derived"), run("derived", [], { format: "derived", signals: lattice })] as RunInfo[];
    expect(homeRecording(many, "derived/m11_0")).toBe("sim");
    expect(reads).toBeLessThanOrEqual(2 * lattice.length);            // read when looked at and when followed: linear
    for (const s of lattice) homeRecording(many, s.id);
    const once = reads;
    for (const s of lattice) homeRecording(many, s.id);
    expect(reads).toBe(once);                                          // kept for this list of files
    homeRecording([...many], "derived/m11_0");                         // a new list (a file opened): read again
    expect(reads).toBeGreaterThan(once);
    // IV2's homeFile (a file at a time) the same way: once per made signal per list
    const fresh = [...many];
    const before = reads;
    expect(homeFile(fresh, "derived/m11_0")).toBe("sim");
    for (const s of lattice) homeFile(fresh, s.id);
    expect(reads - before).toBeLessThanOrEqual(2 * lattice.length);
  });
});
