import { describe, expect, it } from "vitest";
import SHARED from "../../../tests/fixtures/sweeps/study_merge.json";
import { baseFor, conflictWords, mergeStudy, same, settingsDiffer } from "./studyMerge";
import type { Study } from "./studyTypes";

interface Case { name: string; base: Study; mine: Study; theirs: Study; merged: Study; prefer: "mine" | "theirs"; rounds: string; conflicts: string[] }
// the cases svcore/study_merge.py is tested with (backend/tests/test_study_merge.py)
const CASES = SHARED as unknown as Case[];

describe("a study changed here and by another program (E2)", () => {
  for (const c of CASES.filter((x) => x.rounds === "file")) it(c.name, () => {
    const { study, conflicts } = mergeStudy(c.base, c.mine, c.theirs, c.prefer);
    expect(conflicts.map((p) => p.join("."))).toEqual(c.conflicts);
    expect(same(study, c.merged), JSON.stringify(study)).toBe(true);
  });

  it("what was changed on both sides is still in question at the next save", () => {
    const c = CASES.find((x) => x.conflicts.includes("next.batch"))!;
    const { study, conflicts } = mergeStudy(c.base, c.mine, c.theirs);
    const again = mergeStudy(baseFor(c.theirs, c.base, conflicts), study, c.theirs);
    expect(again.conflicts).toEqual([["next", "batch"]]);
  });

  it("the engine's marks are not a change of the settings", () => {
    const s = { version: 1, tables: [{ id: "T1", paths: [] }], next: { batch: 4, stop: { target: 1 } } } as Study;
    expect(settingsDiffer(s, { ...s, history: [], next: { batch: 4, stop: { target: 1, target_goal: "min err" } } })).toBe(false);
    expect(settingsDiffer(s, { ...s, why_different: [{ id: "1" }], numbers_used: 8 })).toBe(false);          // (an answer kept is no setting)
    expect(settingsDiffer(s, { ...s, next: { batch: 5, stop: { target: 1 } } })).toBe(true);
  });

  it("the keys are said in the screen's words, each once", () => {
    const s = { version: 1, tables: [{ id: "T1", paths: [] }] } as Study;
    const t = (k: string, v?: Record<string, string | number>) => (v ? `${k}:${v.name}` : k);
    expect(conflictWords(t as never, s, ["search.params.Kp", "tables.T1.objective", "tables.T1.aggregate", "next.batch"])).toEqual(["smgValues:Kp", "smgGoal", "smgNext"]);
  });
});
