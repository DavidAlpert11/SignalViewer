// IV6: investigation cases - made once per question, shaped in place while fresh, never written by a re-ask (no Undo
// step, nothing unsaved), compared with their snapshot beyond the times' uncertainty.
import { beforeEach, describe, expect, it } from "vitest";
import type { RunInfo } from "./api";
import { caseAnswered, deleteCase, editCase, keepAnswer, missingFiles, snapshotDiff, topOf } from "./cases";
import { useApp, type CaseSnapshot } from "./store";
import { reset, run } from "./test/fixtures";

const runs = [run("a", ["x"]), run("b", ["x"])] as RunInfo[];
const S = (top: [string, number, number?][], n = top.length): CaseSnapshot => ({ at: 1, n, top: top.map(([name, t, u]) => ({ name, t, ...(u ? { u } : {}) })) });
const pv = (b = ["b"], extra: Record<string, unknown> = {}) => ({ a: ["a"], b, align: "start", range: "whole", scope: "all", floor: 0, ...extra });
const st = () => useApp.getState();
const dirty = () => st().wsRev !== st().savedRev;

beforeEach(() => { reset(runs); useApp.setState({ caseOpen: null, caseFresh: null, caseDiff: {}, savedRev: 0, wsRev: 0 }); });

describe("snapshotDiff: what differs, beyond the uncertainty", () => {
  const was = S([["torque", 3, 0.1], ["speed", 3.5, 0.1], ["flow", 4.2], ["pressure", 5]]);
  it("the same answer, and times within their uncertainty, are no difference", () => {
    expect(snapshotDiff(was, was)).toBeNull();
    expect(snapshotDiff(was, S([["torque", 3.05, 0.1], ["speed", 3.5], ["flow", 4.2], ["pressure", 5]]))).toBeNull();
  });
  it("a tie for the first within the uncertainty is not another first", () => {
    expect(snapshotDiff(was, S([["speed", 2.95, 0.1], ["torque", 3, 0.1], ["flow", 4.2], ["pressure", 5]]))?.first).toBeUndefined();
  });
  it("names the first signal, the order, a time moved, what left and came, the count", () => {
    const d = snapshotDiff(was, S([["flow", 1], ["speed", 3.5, 0.1], ["torque", 3.9, 0.1], ["level", 6]], 9))!;
    expect(d.first).toEqual({ was: "torque", now: "flow" });
    expect(d.order).toEqual(["torque", "speed"]);
    expect(d.moved.map((m) => [m.name, m.was, m.now])).toEqual([["torque", 3, 3.9], ["flow", 4.2, 1]]);
    expect(d.gone).toEqual(["pressure"]);
    expect(d.added).toEqual(["level"]);
    expect(d.n).toEqual({ was: 4, now: 9 });
  });
  it("nothing first now", () => {
    expect(snapshotDiff(was, S([]))!.first).toEqual({ was: "torque", now: null });
  });
  it("topOf: earliest first, ten", () => {
    expect(topOf(Array.from({ length: 12 }, (_, i) => ({ name: `s${i}`, t: 12 - i }))).map((x) => x.name)).toEqual(
      ["s11", "s10", "s9", "s8", "s7", "s6", "s5", "s4", "s3", "s2"]);
  });
});

describe("caseAnswered: when a case is made or changed", () => {
  it("a new question makes a case: one Undo step, the work unsaved; its files named", () => {
    const id = caseAnswered("divergence", pv(), S([["x", 3]]))!;
    expect(st().ws.cases).toHaveLength(1);
    expect(st().ws.cases![0]).toMatchObject({ id, kind: "divergence", files: [{ id: "a", name: "a.csv" }, { id: "b", name: "b.csv" }] });
    expect(st().past).toHaveLength(1);
    expect(dirty()).toBe(true);
    expect(st().caseOpen).toBe(id);
  });

  it("the fresh case follows the question in place, in the same Undo step", () => {
    const id = caseAnswered("divergence", pv(), S([["x", 3]]))!;
    caseAnswered("divergence", pv(["b"], { floor: 0.02 }), S([["x", 4]]));
    expect(st().ws.cases).toHaveLength(1);
    expect(st().ws.cases![0]).toMatchObject({ id, settings: { floor: 0.02 }, snapshot: { top: [{ name: "x", t: 4 }] } });
    expect(st().past).toHaveLength(1);
    st().undo();
    expect(st().ws.cases ?? []).toHaveLength(0);
  });

  it("a fresh case after something else was changed: its own Undo step", () => {
    caseAnswered("divergence", pv(), S([["x", 3]]));
    st().commit((w) => { w.tabs[0].name = "other"; return w; });
    caseAnswered("divergence", pv(["b"], { floor: 0.02 }), S([["x", 4]]));
    expect(st().past).toHaveLength(3);
    st().undo();
    expect(st().ws.tabs[0].name).toBe("other");
  });

  it("a touched case is kept: the next question makes another", () => {
    const id = caseAnswered("divergence", pv(), S([["x", 3]]))!;
    editCase(id, { notes: "kt changed" });
    caseAnswered("divergence", pv(["b"], { floor: 0.02 }), S([["x", 4]]));
    expect(st().ws.cases!.map((c) => c.notes ?? "")).toEqual(["kt changed", ""]);
  });

  it("the same question again writes nothing - no Undo step, nothing unsaved - and says how it differs", () => {
    const id = caseAnswered("divergence", pv(), S([["x", 3]]))!;
    useApp.setState({ caseFresh: null, caseOpen: null });
    st().markSaved();
    const past = st().past.length;
    expect(caseAnswered("divergence", { ...pv(), scope: "all" }, S([["x", 3]]))).toBe(id);
    expect(st().caseDiff[id].diff).toBeNull();
    expect(caseAnswered("divergence", pv(), S([["x", 5]]))).toBe(id);
    expect(st().caseDiff[id].diff?.moved[0]).toMatchObject({ name: "x", was: 3, now: 5 });
    expect(st().past.length).toBe(past);
    expect(dirty()).toBe(false);
    expect(st().ws.cases![0].snapshot!.top[0].t).toBe(3);                 // the snapshot never changes by itself
    keepAnswer(id);                                                        // ... only when asked: one Undo step
    expect(st().ws.cases![0].snapshot!.top[0].t).toBe(5);
    expect(st().caseDiff[id].diff).toBeNull();
    expect(st().past.length).toBe(past + 1);
  });

  it("an unknown kind makes no case", () => {
    expect(caseAnswered("nope", {}, S([]))).toBeNull();
    expect(st().ws.cases ?? []).toHaveLength(0);
  });
});

describe("the user's changes", () => {
  it("status, notes, conclusion: one Undo step each; open and empty are left out of the saved case", () => {
    const id = caseAnswered("whatChanged", { a: 1, b: 2, rec: ["a"], scope: "file" }, S([["x", 1.5]]))!;
    editCase(id, { status: "explained", conclusion: "the gain" });
    expect(st().ws.cases![0]).toMatchObject({ status: "explained", conclusion: "the gain" });
    editCase(id, { status: "open", conclusion: "" });
    expect("status" in st().ws.cases![0] || "conclusion" in st().ws.cases![0]).toBe(false);
    st().undo();
    expect(st().ws.cases![0].status).toBe("explained");
    deleteCase(id);
    expect(st().ws.cases).toEqual([]);
    expect(st().caseOpen).toBeNull();
  });

  it("a file is open only with the same id AND name (another session's file may carry the id)", () => {
    const id = caseAnswered("divergence", pv(), S([["x", 3]]))!;
    const c = st().ws.cases!.find((x) => x.id === id)!;
    expect(missingFiles(c, runs)).toEqual([]);
    expect(missingFiles(c, [run("a", ["x"]), run("b", ["x"], { name: "other.csv" })] as RunInfo[])).toEqual([{ id: "b", name: "b.csv" }]);
  });
});
