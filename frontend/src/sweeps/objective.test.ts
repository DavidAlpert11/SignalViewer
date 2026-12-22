import { describe, expect, it } from "vitest";
import { objectiveOf, termsOf, type Term } from "./objective";
import { goalToStudy, studyToGoal } from "./studyRoles";
import { emptyQuestion, materialize } from "./model";

const T: Term[] = [{ column: "a", direction: "min", weight: 3 }, { column: "b", direction: "max", weight: 1 }];

describe("several outputs to optimise, one number (SM-E17)", () => {
  it("makes the server's expression, and reads the terms back only while it is that one", () => {
    const o = objectiveOf(T);
    expect(o).toMatchObject({ expr: "0.75 * (a) + -0.25 * (b)", sense: "min" });          // as svcore/objective.py
    expect(termsOf(o)).toEqual(T);
    expect(termsOf({ ...o, expr: "a" })).toEqual([]);
    expect(objectiveOf(T.map((t) => ({ ...t, lo: 1, hi: 3 }))).expr).toBe("0.75 * ((a) - 1) / 2 + 0.25 * (3 - (b)) / 2");
    expect(objectiveOf([T[1]])).toEqual({ expr: "b", sense: "max" });
  });
  it("goes from the table's goal to the study and back with its weights and scales", () => {
    const q = materialize({ ...emptyQuestion(), goals: [{ name: "1", conditions: [], combine: "and", optimize: [{ ...T[0], lo: 0, hi: 5 }, T[1]] }] });
    const { patch, tableOnly } = goalToStudy(q);
    expect(tableOnly).toEqual([]);
    expect(termsOf(patch.objective)).toEqual([{ ...T[0], lo: 0, hi: 5 }, T[1]]);
    expect(studyToGoal(patch).question.objectives).toEqual([{ ...T[0], lo: 0, hi: 5 }, T[1]]);
  });
  it("carries a formula column as its formula", () => {
    const q = materialize({ ...emptyQuestion(), derived: [{ name: "c", kind: "row", expr: "a * 2" }],
      goals: [{ name: "1", conditions: [], combine: "and", optimize: [T[0], { column: "c", direction: "min", weight: 1 }] }] });
    const { patch } = goalToStudy(q);
    expect(patch.objective?.expr).toBe("0.75 * (a) + 0.25 * ((a * 2))");
    expect(studyToGoal(patch).question.derived).toEqual([{ name: "c", kind: "row", expr: "a * 2" }]);
  });
});
