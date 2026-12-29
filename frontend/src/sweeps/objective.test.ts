import { describe, expect, it } from "vitest";
import { objectiveOf, termsOf, type Term } from "./objective";
import { goalToStudy, studyToGoal } from "./studyRoles";
import { dropScales, newSetupStudy, renameColumn, setFront, setPlanTerm } from "./setup";
import { emptyQuestion, materialize } from "./model";
import { lookedFor } from "./studyStore";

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
  it("keeps the choice of the whole front: in the study, on the table, and when a weight, a scale or a name changes", () => {
    const s = setFront({ ...newSetupStudy("x"), tables: [{ id: "T1", paths: [], roles: { a: "output", b: "output" }, objective: objectiveOf(T) }] }, true), of = (x: typeof s) => x.tables[0].objective;
    expect(of(s)).toMatchObject({ front: true, terms: T });
    expect(studyToGoal(s.tables[0]).question.rankBy).toBe("pareto");
    expect(goalToStudy(studyToGoal(s.tables[0]).question).patch.objective?.front).toBe(true);
    expect(of(setPlanTerm(structuredClone(s), "a", { weight: 7 }))?.front).toBe(true);
    expect(of(dropScales(structuredClone(s)))?.front).toBe(true);
    expect(of(renameColumn(structuredClone(s), "a", "cost"))).toMatchObject({ front: true, terms: [{ column: "cost" }, { column: "b" }] });
    expect(of(setPlanTerm(structuredClone(s), "a", { direction: "" }))).toEqual({ expr: "b", sense: "max" });      // one goal: no front
    const back = setFront(structuredClone(s), false);
    expect("front" in of(back)!).toBe(false);
    // with several tables no front is looked for, whatever the file says: the page goes by the weights, as the loop does
    const two = { ...s, tables: [s.tables[0], { ...s.tables[0], id: "T2" }] };
    expect(lookedFor(s, s.tables[0])).toBe(s.tables[0]);
    expect(studyToGoal(lookedFor(two, two.tables[0])).question.rankBy).toBeUndefined();
    expect(two.tables[0].objective?.front).toBe(true);
    expect(studyToGoal(back.tables[0], studyToGoal(s.tables[0]).question).question.rankBy).toBeUndefined();
  });
  it("carries a formula column as its formula", () => {
    const q = materialize({ ...emptyQuestion(), derived: [{ name: "c", kind: "row", expr: "a * 2" }],
      goals: [{ name: "1", conditions: [], combine: "and", optimize: [T[0], { column: "c", direction: "min", weight: 1 }] }] });
    const { patch } = goalToStudy(q);
    expect(patch.objective?.expr).toBe("0.75 * (a) + 0.25 * ((a * 2))");
    expect(studyToGoal(patch).question.derived).toEqual([{ name: "c", kind: "row", expr: "a * 2" }]);
  });
});
