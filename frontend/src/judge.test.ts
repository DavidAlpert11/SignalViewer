// T1: judge.ts - the baseline proposed, the verdict per file (26.U4)
import { expect, test } from "vitest";
import type { CompareAllRow } from "./api";
import { proposeBaseline, runDistances, setGolden, verdicts, verdictText } from "./judge";

const r = (id: string, name: string) => ({ id, name, path: `/d/${name}` });

test("a golden run, else a name that says reference, else the first", () => {
  expect(proposeBaseline([r("1", "run_a.csv"), r("2", "run_b.csv")])).toBe("1");
  expect(proposeBaseline([r("1", "today.csv"), r("2", "golden_run.csv")])).toBe("2");
  expect(proposeBaseline([r("1", "flight3.bin"), r("2", "ref.bin")])).toBe("2");
  expect(proposeBaseline([r("1", "prefix.csv"), r("2", "b.csv")])).toBe("1");          // "ref" inside a word is not it
  setGolden("/d/run_b.csv", true);
  expect(proposeBaseline([r("1", "golden.csv"), r("2", "run_b.csv")])).toBe("2");
  setGolden("/d/run_b.csv", false);
});

test("per file: the signals judged, those outside - worst first; unjudged are not counted", () => {
  const rows = [
    { name: "A", diffs: [{ run: "x", pass: false, outsidePct: 2 }, { run: "y", pass: true }] },
    { name: "B", diffs: [{ run: "x", pass: false, outsidePct: 9 }, { run: "y", pass: true }] },
    { name: "C", diffs: [{ run: "x", pass: null }, { run: "y", pass: null }] },
  ] as unknown as CompareAllRow[];
  const v = verdicts(rows, "base", ["base", "x", "y"]);
  expect(v.map((f) => [f.run, f.judged, f.failed.map((x) => x.name)])).toEqual([["x", 2, ["B", "A"]], ["y", 2, []]]);
});

test("M2: against a reference - the run that differs most first, with or without tolerances", () => {
  const rows = [
    { name: "Pos", diffs: [{ run: "s1", pass: true, rmsPct: 1 }, { run: "s5", pass: false, outsidePct: 40, rmsPct: 30, noise: { verdict: "different", why: "noise" } }, { run: "s2", pass: true, rmsPct: 2 }] },
    { name: "Rate", diffs: [{ run: "s1", pass: true, rmsPct: 3 }, { run: "s5", pass: false, outsidePct: 20, rmsPct: 50, noise: { verdict: "different", why: "noise" } }, { run: "s2", pass: true, rmsPct: 4 }] },
  ] as unknown as CompareAllRow[];
  expect(verdicts(rows, "sol", ["s1", "s2", "s5", "sol"]).map((v) => v.run)).toEqual(["s5", "s1", "s2"]);
  const d = runDistances(rows, "sol", ["s1", "s2", "s5", "sol"]);
  expect(d.map((x) => x.run)).toEqual(["s5", "s2", "s1"]);
  expect(d[0].rmsPct).toBeCloseTo(40);
  expect(d[0].worst).toBe("Rate");
  expect(d.map((x) => [x.differ, x.signals])).toEqual([[2, 2], [0, 2], [0, 2]]);     // the others: nothing beyond their noise
});

test("CMP-1: a file whose data is missing is never said to be within; against all zeros a difference still counts", () => {
  const rows = [
    { name: "A", diffs: [{ run: "x", pass: true, within: "pass", rmsPct: 1, rmsDiff: 1 }] },
    { name: "Gap", diffs: [{ run: "x", pass: null, within: "unknown", missingPct: 20, rmsPct: 0, rmsDiff: 0 }] },
    { name: "Zero", diffs: [{ run: "x", rmsPct: null, rmsDiff: 5, noise: { verdict: "different", why: "digits" } }] },
  ] as unknown as CompareAllRow[];
  const v = verdicts(rows, "base", ["base", "x"])[0];
  expect([v.judged, v.failed.length, v.unknown]).toEqual([1, 0, 1]);
  const say = (k: string, p?: Record<string, string | number>) => `${k}:${JSON.stringify(p)}`;
  expect(verdictText(say as never, v)).toBe('judgePassAll:{"of":1} · judgeUnknownN:{"n":1}');
  expect(runDistances(rows, "base", ["base", "x"])[0]).toMatchObject({ signals: 3, differ: 1, worst: "Zero" });
});
