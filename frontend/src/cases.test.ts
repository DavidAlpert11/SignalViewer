// IV6: investigation cases - made once per question, shaped in place while fresh, never written by a re-ask (no Undo
// step, nothing unsaved), compared with their snapshot beyond the times' uncertainty.
import { beforeEach, describe, expect, it, vi } from "vitest";
import { api, type RunInfo } from "./api";
import { addCaseToReport, caseAnswered, caseRef, caseReportText, checkAllCases, deleteCase, editCase, keepAnswer, missingFiles, refBy, snapshotDiff } from "./cases";
import { topOf } from "./investigationKinds";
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

  it("Keep this answer keeps how the case was looked at (P5: search, order, filters)", () => {
    const view = { q: "roll", sort: "peak" };
    const id = caseAnswered("divergence", pv(), { ...S([["x", 3]]), detail: { view } })!;
    useApp.setState({ caseFresh: null, caseOpen: null });
    caseAnswered("divergence", pv(), { ...S([["x", 5]]), detail: {} });
    keepAnswer(id);
    expect(st().ws.cases![0].snapshot!.top[0].t).toBe(5);
    expect((st().ws.cases![0].snapshot!.detail as { view?: unknown }).view).toEqual(view);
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

describe("IV7b: the account compared, a case into the report, every case checked again", () => {
  const E = (kind: string, t: number, signals: string[], u?: number) => ({ kind, t, signals, ...(u ? { u } : {}) });
  it("the first event and the sequence of kinds (unknown kinds by name); an older snapshot with no account is not compared", () => {
    const was = { ...S([["x", 3]]), events: [E("parted", 3, ["x"]), E("jump", 4, ["y"], 0.1), E("cascade", 6, ["y", "z"])] };
    expect(snapshotDiff(was, { ...was })).toBeNull();
    expect(snapshotDiff(was, { ...was, events: [E("parted", 3, ["x"]), E("jump", 4.05, ["y"]), E("cascade", 6, ["y", "z"])] })).toBeNull();
    const d = snapshotDiff(was, { ...was, events: [E("parted", 3, ["x"]), E("newKind", 3.5, ["w"]), E("jump", 4, ["y"]), E("cascade", 6, ["y"])] })!;
    expect(d.event).toEqual({ was: E("jump", 4, ["y"], 0.1), now: E("newKind", 3.5, ["w"]) });
    expect(d.kinds).toEqual({ was: ["parted", "jump", "cascade"], now: ["parted", "newKind", "jump", "cascade"] });
    expect(snapshotDiff(S([["x", 3]]), was)).toBeNull();
  });

  it("refBy: tags when the case reads the first recordings in order, each tagged; else names", () => {
    reset([run("a", ["x"], { tag: "A" }), run("b", ["x"], { tag: "B" }), run("c", ["x"], { tag: "C" })] as RunInfo[]);
    const id = caseAnswered("divergence", pv(), S([["x", 3]]))!;
    const c = () => st().ws.cases!.find((x) => x.id === id)!;
    expect(refBy(c(), st().runs)).toBe("tag");
    expect(caseRef(c(), st().runs)).toBe("parted A B");
    editCase(id, { notes: "n" });
    const id2 = caseAnswered("divergence", pv(["c"]), S([["x", 3]]))!;
    expect(refBy(st().ws.cases!.find((x) => x.id === id2)!, st().runs)).toBe("name");
    expect(caseRef(st().ws.cases!.find((x) => x.id === id2)!, st().runs)).toBe("parted a.csv c.csv");
  });

  it("the report's text: the name as heading, status, how it is there, the conclusion, the notes only when ticked", () => {
    const id = caseAnswered("divergence", pv(), S([["x", 3]]))!;
    editCase(id, { status: "explained", conclusion: "kt", notes: "working" });
    const c = st().ws.cases![0];
    const live = caseReportText(c, "en", "live", "[[parted A B]]");
    expect(live).toMatch(/^## .+\n\n\*Status: Explained\* · Computed again each time the report is built\.\n\n\*\*Conclusion:\*\* kt\n\n\[\[parted A B\]\]\n$/);
    expect(live).not.toContain("working");
    editCase(id, { notesInReport: true });
    const frozen = caseReportText(st().ws.cases![0], "he", "frozen", "table");
    expect(frozen).toContain("**הערות:** working");
    expect(frozen).toContain("a.csv, b.csv");
  });

  it("live: the part's marker into the report, one Undo; frozen: the server's text and its picture kept as an asset", async () => {
    const id = caseAnswered("divergence", pv(), S([["x", 3]]))!;
    const past = st().past.length;
    await addCaseToReport(id, "live", "name");
    expect(st().ws.report!.doc!.text).toContain("[[parted a.csv b.csv]]");
    expect(st().past.length).toBe(past + 1);
    const spy = vi.spyOn(api, "reportFreeze").mockResolvedValue({ markdown: "frozen table ![h](asset:p1)\n",
      assets: { p1: { name: "h", mime: "image/png", data: "AA==", w: 2, h: 1 } } });
    await addCaseToReport(id, "frozen");
    expect(spy).toHaveBeenCalledWith("parted a.csv b.csv", ["a", "b"], "en");
    expect(st().ws.report!.doc!.text).toContain("frozen table ![h](asset:p1)");
    expect(st().ws.report!.assets!.p1.w).toBe(2);
    expect(st().past.length).toBe(past + 2);
    spy.mockRestore();
  });

  it("Check every case again: each case whose files are open run by its kind's call, marked; nothing written", async () => {
    const id = caseAnswered("divergence", pv(), S([["x", 3]]))!;
    editCase(id, { notes: "n" });
    const gone = caseAnswered("divergence", pv(["zz"]), S([["x", 3]]))!;        // a file not open: not run
    st().markSaved();
    const past = st().past.length;
    const spy = vi.spyOn(api, "divergence").mockResolvedValue({ ranked: [{ name: "x", t: 4 }], same: [], already: [], skipped: [],
      range: { kind: "whole", t0: 0, t1: 10 }, inputs: [] } as never);
    await checkAllCases();
    expect(spy).toHaveBeenCalledTimes(1);
    expect(st().caseDiff[id].diff?.moved[0]).toMatchObject({ was: 3, now: 4 });
    expect(st().caseDiff[gone]).toBeUndefined();
    expect(st().caseChecking).toBeNull();
    expect(st().past.length).toBe(past);
    expect(dirty()).toBe(false);
    spy.mockRestore();
  });
});
