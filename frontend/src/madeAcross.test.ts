// IV3 (owner, 2026-12-17): work done on one file repeated on others - a made signal's label names its recording (the
// original and its copies alike), a copy is the same signal as its original (one colour / style key, pairs across
// recordings), lines made from a hidden recording hide with it, and *Make also for* makes it (and its group) elsewhere.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { api, type RunInfo, type SignalInfo } from "./api";
import { initialWorkspace, isHiddenRec, sameSignalKey, shownPlot, signalName, useApp, type PlotSignal } from "./store";
import { reset, run } from "./test/fixtures";
import { derivedLabel, derivedParts } from "./derivedLabel";
import { copyBase, madeTag } from "./recordings";
import { alsoTargets, madeTogether, makeFor, peerName } from "./peers";
import { acrossRecordings } from "./quickOps";

const Q = (r: string) => ["q.w", "q.x", "q.y", "q.z"].map((n) => `${r}/${n}`);
const P = { fn: "attconv", att: "quat", out: "euler", out_order: "321", group: "q_euler321" };
const made = (name: string, sources: string[], params: Record<string, unknown> = {}, op = "vector"): SignalInfo =>
  ({ id: `derived/${name}`, name, op, sources, params } as SignalInfo);
const files = () => [
  run("a", ["q.w", "q.x", "q.y", "q.z", "Speed"], { tag: "A", color: "#111111" }),
  run("b", ["q.w", "q.x", "q.y", "q.z", "Speed"], { tag: "B", color: "#222222" }),
  run("c", ["q.w", "q.x", "q.y", "q.z"], { tag: "C", color: "#333333" }),
];
const euler = (r: string, suffix = "") => ["roll", "pitch", "yaw"].map((c, axis) => made(`q_euler321.${c}${suffix}`, Q(r), { ...P, axis }));
const withDerived = (sigs: SignalInfo[], fs = files()) => [...fs, run("derived", [], { format: "derived", signals: sigs })] as RunInfo[];
const line = (sig: string): PlotSignal => ({ sig, color: "#0072B2", width: 2, scale: 1, offset: 0 });

let runs: RunInfo[];
beforeEach(() => {
  runs = withDerived([...euler("a"), ...euler("b", " (b.csv)"), made("derivative(Speed)", ["a/Speed"], {}, "derivative"),
    made("derivative(Speed) (b.csv)", ["b/Speed"], {}, "derivative"), made("my roll", Q("a"), { ...P, group: "q_euler321_2" })]);
  reset(runs);
});
afterEach(() => vi.restoreAllMocks());
const of = (name: string) => runs.find((r) => r.id === "derived")!.signals.find((s) => s.name === name);

describe("labels", () => {
  it("with two or more recordings: the original and its copy read alike, each with its recording's tag", () => {
    expect(derivedLabel(runs, of("q_euler321.roll"), "en")).toBe("q → Euler 3-2-1 · roll · A");
    expect(derivedLabel(runs, of("q_euler321.roll (b.csv)"), "en")).toBe("q → Euler 3-2-1 · roll · B");
    expect(derivedLabel(runs, of("q_euler321.roll (b.csv)"), "he")).toBe("q ← אוילר 3-2-1 · גלגול · B");
    expect(derivedParts(runs, of("q_euler321.yaw (b.csv)"), "en")).toEqual({ group: "q → Euler 3-2-1", comp: "yaw · B" });
    expect(signalName(runs, "derived/derivative(Speed) (b.csv)")).toBe("derivative(Speed) · B");
    expect(signalName(runs, "derived/derivative(Speed)")).toBe("derivative(Speed) · A");
    expect(signalName(runs, "derived/my roll")).toBe("my roll · A");          // a user's name wins; the tag still tells
  });
  it("one recording: no tag; the stored names and ids stay", () => {
    const one = withDerived(euler("a"), files().slice(0, 1));
    reset(one);
    expect(madeTag(one, "derived/q_euler321.roll")).toBe("");
    expect(signalName(one, "derived/q_euler321.roll")).toBe("q → Euler 3-2-1 · roll");
    expect(of("q_euler321.roll (b.csv)")!.id).toBe("derived/q_euler321.roll (b.csv)");
  });
  it("a made signal of two recordings has no tag", () => {
    const two = withDerived([made("Speed − Speed", ["a/Speed", "b/Speed"], {}, "sub")]);
    expect(derivedLabel(two, two[3].signals[0], "en")).toBeNull();
  });
  it("a copy's stored name: the original's name and the file it was made for, a copy of a copy too", () => {
    expect(peerName(runs, "q_euler321.roll", "c")).toBe("q_euler321.roll (c.csv)");
    expect(peerName(runs, "q_euler321.roll (b.csv)", "c")).toBe("q_euler321.roll (c.csv)");
    expect(copyBase(runs, "Speed (filtered)")).toBe("Speed (filtered)");       // not a file's name: the user's
  });
});

describe("a copy is the same signal as its original", () => {
  it("one name key: one colour in a plot of one recording, one style in a plot of several", () => {
    expect(sameSignalKey("derived/q_euler321.roll (b.csv)")).toBe(sameSignalKey("derived/q_euler321.roll"));
    expect(sameSignalKey("derived/derivative(Speed) (b.csv)")).toBe(sameSignalKey("derived/derivative(Speed)"));
  });
  it("pairs across recordings by name (A − B of the made signals)", () => {
    const ac = acrossRecordings(["derived/q_euler321.roll", "derived/q_euler321.pitch", "derived/q_euler321.roll (b.csv)", "derived/q_euler321.pitch (b.csv)"], runs);
    expect(ac?.recs.map((r) => r.sigs)).toEqual([["derived/q_euler321.roll", "derived/q_euler321.pitch"],
      ["derived/q_euler321.roll (b.csv)", "derived/q_euler321.pitch (b.csv)"]]);
  });
  it("hiding a recording hides the lines made from it", () => {
    const p = { ...initialWorkspace().tabs[0].plots[0], signals: [line("a/Speed"), line("derived/derivative(Speed)"), line("derived/derivative(Speed) (b.csv)")] };
    expect(shownPlot(p, runs, ["a"]).signals.map((s) => s.sig)).toEqual(["derived/derivative(Speed) (b.csv)"]);
    expect(isHiddenRec(runs, ["b"], "derived/derivative(Speed) (b.csv)")).toBe(true);
  });
});

describe("Make also for", () => {
  it("the other recordings, with whether it is there and whether they have its sources", () => {
    expect(alsoTargets(runs, "derived/derivative(Speed)").map((x) => [x.rec.id, x.has, x.can])).toEqual([["b", true, true], ["c", false, false]]);
    expect(alsoTargets(runs, "derived/q_euler321.roll").map((x) => [x.rec.id, x.has, x.can])).toEqual([["b", true, true], ["c", false, true]]);
  });
  it("a vector's component brings its group (of its own file only)", () => {
    expect(madeTogether(runs, "derived/q_euler321.pitch")).toEqual(["derived/q_euler321.roll", "derived/q_euler321.pitch", "derived/q_euler321.yaw"]);
  });
  it("makes the group for the chosen file, with copies beside the originals in the plots when Link plots is on (one Undo)", async () => {
    const created: [string, string[], string | undefined][] = [];
    vi.spyOn(api, "createDerived").mockImplementation(async (op, sources, params, name) => {
      created.push([op, sources, name]);
      const st = useApp.getState();
      const d = st.runs.find((r) => r.id === "derived")!;
      const s = made(name!, sources, params, op);
      return { id: s.id, runs: st.runs.map((r) => (r === d ? { ...d, signals: [...d.signals, s] } : r)) } as never;
    });
    useApp.setState({ linkRuns: true });
    useApp.getState().commit((ws) => { ws.tabs[0].plots[0].signals = [line("derived/q_euler321.roll")]; return ws; });
    const undo = useApp.getState().past.length;
    const n = await makeFor(madeTogether(runs, "derived/q_euler321.roll"), ["b", "c"], false);
    expect(n).toBe(3);                                                         // b has them already
    expect(created.map((c) => c[2])).toEqual(["q_euler321.roll (c.csv)", "q_euler321.pitch (c.csv)", "q_euler321.yaw (c.csv)"]);
    expect(created[0][1]).toEqual(Q("c"));
    expect(useApp.getState().ws.tabs[0].plots[0].signals.map((s) => s.sig)).toEqual(["derived/q_euler321.roll", "derived/q_euler321.roll (c.csv)"]);
    expect(useApp.getState().past.length).toBe(undo + 1);
    expect(signalName(useApp.getState().runs, "derived/q_euler321.roll (c.csv)")).toBe("q → Euler 3-2-1 · roll · C");
  });
});
