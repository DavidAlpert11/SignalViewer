// 26.U7 / UAT: files opened with something to say about their data - one note, not one per file
import { describe, expect, it, vi } from "vitest";
import { api } from "./api";
import { useApp } from "./store";
import { reset, run } from "./test/fixtures";
import { causeNames, checkQuality, gapsSaid, goToFinding, qualityCauses } from "./quality";
import { activeTab } from "./store";
import type { RunQuality, SignalQuality } from "./api";

const q = (withIssues: number) => ({ checked: 3, withIssues, count: { missing: withIssues, gaps: 0, duplicates: 0, backwards: 0, rateChanges: 0 }, signals: {} });

describe("checkQuality", () => {
  it("one file: its own note; several: one note naming them", async () => {
    reset([run("a", ["x"]), run("b", ["x"]), run("c", ["x"])]);
    const spy = vi.spyOn(api, "runQuality").mockImplementation(async (id: string) => q(id === "c" ? 0 : 1) as never);
    await checkQuality(["a"]);
    expect(useApp.getState().toasts.map((t) => t.text)).toEqual([expect.stringContaining("a.csv: the data itself has")]);
    useApp.setState({ toasts: [] });
    await checkQuality(["a", "b", "c"]);
    const texts = useApp.getState().toasts.map((t) => t.text);
    expect(texts).toHaveLength(1);
    expect(texts[0]).toContain("2 files have holes or bad times in their data (a.csv, b.csv)");
    spy.mockRestore();
  });
});

/* US-1: one finding per cause; a finding goes to its place */
const sq = (name: string, over: Partial<SignalQuality> = {}): SignalQuality => ({ name, n: 100, rate: 100, missing: 0, missingPct: 0, allMissing: false,
  gaps: 0, gapTime: 0, firstGap: null, duplicates: 0, backwards: 0, rateChanges: [], issues: [], ...over });
const hole = { gaps: 1, gapTime: 3.01, firstGap: 44.99, issues: ["gaps"] };
const rq = (signals: SignalQuality[]): RunQuality => ({ signals, checked: signals.length, withIssues: signals.filter((s) => s.issues.length).length, sorted: false,
  count: { missing: 0, gaps: 0, duplicates: 0, backwards: 0, rateChanges: 0 } });

describe("findings", () => {
  it("a hole in the rows is one cause for every column; a signal with something else is its own", () => {
    const q = rq([sq("Speed", hole), sq("RPM", hole), sq("Temp", hole), sq("Holes", { ...hole, missing: 40, missingPct: 4, issues: ["missing", "gaps"] }), sq("Fine")]);
    const causes = qualityCauses(q, "en");
    expect(causes.map((c) => c.names)).toEqual([["Speed", "RPM", "Temp"], ["Holes"]]);
    expect(causes[0].at).toBe(44.99);
    expect(causes[0].end).toBeCloseTo(48, 6);
    expect(causeNames(causes[0], 5, "en")).toBe("Speed, RPM, Temp");
    expect(causeNames(qualityCauses(rq([sq("a", hole), sq("b", hole)]), "en")[0], 2, "en")).toBe("all 2 signals");
    // the automatic gap flag of the same hole is that finding, not a second one - also with the file shifted in time
    const flags = [{ kind: "gap" as const, signal: "", a: 46.99, b: 50 }, { kind: "spike" as const, signal: "P", a: 30, b: 30.03 }];
    expect([...gapsSaid(causes, flags, 2)]).toEqual([0]);
    expect(gapsSaid(causes, flags, 0).size).toBe(0);
  });

  it("goes to the place: zoom and one cursor; the signal joins the active plot once; a pair of cursors stays", () => {
    reset([run("a", ["x", "y"])]);
    goToFinding(44.99, 48, "a/y");
    let st = useApp.getState();
    expect(activeTab(st.ws).plots[0].signals.map((s) => s.sig)).toEqual(["a/y"]);
    expect(st.cursor.on && st.cursor.t1).toBe(44.99);
    expect(Object.values(st.ranges)[0]![0]).toBeLessThan(44.99);
    useApp.setState({ cursor: { on: true, dual: true, t1: 29, t2: 31, active: 1 } });
    goToFinding(10, null, "a/y");
    st = useApp.getState();
    expect(activeTab(st.ws).plots[0].signals).toHaveLength(1);          // already shown: not added again
    expect([st.cursor.t1, st.cursor.t2]).toEqual([29, 31]);            // the user's cursors were not moved
    const r = Object.values(st.ranges)[0]!;
    expect(r[0]).toBeLessThan(10); expect(r[1]).toBeGreaterThanOrEqual(10);
    // a pair a finding itself put (a stretch's two edges) is not the user's: the next finding replaces it
    useApp.setState({ cursor: { on: false, dual: false, t1: null, t2: null, active: 1 } });
    goToFinding(44.99, 48, "a/y");
    expect(useApp.getState().cursor).toMatchObject({ dual: true, t1: 44.99, t2: 48 });
    goToFinding(30, 30.03, "a/y");
    expect(useApp.getState().cursor).toMatchObject({ dual: true, t1: 30, t2: 30.03 });
  });
});
