/* The names a person's own table has, into the study's expressions and back (backend/tests/test_column_names.py asks the server the same). */
import { describe, expect, it } from "vitest";
import { columnOf, limitOf, namesIn, readable, ref, renameNames } from "./colRef";
import { emptyQuestion } from "./model";
import { goalToStudy, studyToGoal } from "./studyRoles";
import { newSetupStudy, planGoal, renameColumn, setPlanLimit, setPlanTerm } from "./setup";

const NAMES = ["miss distance", "miss [m]", "miss.x", "miss #2", "miss (worst)", "סטייה מרבית", "סטייה", "מח\"ש", "it's", "a-b", "2nd miss", "class", "e", "a__b", "50%", "a and b", "x<y", "a <= 3 b", "back\\slash", "v/v0", "miss"];

describe("a column by any name", () => {
  it.each(NAMES)("%s", (name) => {
    const e = ref(name);
    expect(columnOf(e)).toBe(name);
    expect(limitOf(`${e} <= -3.5`)).toEqual({ column: name, op: "<=", value: -3.5 });
    expect(limitOf(`(${e} > 3)`)).toEqual({ column: name, op: ">", value: 3 });
    expect(limitOf(`3 >= ${e}`)).toEqual({ column: name, op: "<=", value: 3 });
    expect(readable(`${e} <= 3`)).toBe(`${name} <= 3`);
    if (name !== "miss") {
      expect(renameNames('miss <= 3 and k > miss_2 and col("miss") > 1', { miss: name })).toBe(`${e} <= 3 and k > miss_2 and ${e} > 1`);
      expect(renameNames(`${e} <= 3`, { [name]: "miss" })).toBe("miss <= 3");
    }
    expect(namesIn(`${e} * 2 < k`)).toEqual([name, "k"]);
    // the goal of the Results page, into the study and back: limits, one goal and two
    const o = [{ column: name, direction: "min" as const, weight: 1 }, { column: "k", direction: "max" as const, weight: 2 }];
    for (const objectives of [[o[0]], o]) {
      const q = emptyQuestion();
      q.goals = [{ ...q.goals[0], optimize: objectives, conditions: [{ column: name, op: "<=", value: 30, mode: "all" }] }];
      const w = goalToStudy(q);
      expect(w.tableOnly).toEqual([]);
      const back = studyToGoal(w.patch);
      expect(back.unread).toEqual([]);
      const g = back.question.goals[back.question.active];
      expect(g.conditions.map((c) => [c.column, c.op, c.value])).toEqual([[name, "<=", 30]]);
      expect(g.optimize.map((x) => [x.column, x.direction])).toEqual(objectives.map((x) => [x.column, x.direction]));
      expect(back.question.derived).toEqual([]);
    }
    // ... and the plan's, with the column renamed there
    let s = newSetupStudy("t");
    s.tables[0].roles = { miss: "output", k: "output" };
    s = setPlanLimit(setPlanTerm(s, "miss", { direction: "min" }), "miss", "<=", 40);
    if (name !== "miss") s = renameColumn(s, "miss", name);
    expect(planGoal(s)).toMatchObject({ limits: { [name]: { "<=": 40 } }, other: [] });
    expect(planGoal(s).terms.map((x) => x.column)).toEqual([name]);
    expect(planGoal(setPlanLimit(s, name, "<=", null)).limits).toEqual({});
  });

  it("a limit as a person writes it, and what is no name", () => {
    expect(limitOf("miss distance [m] < 5")).toEqual({ column: "miss distance [m]", op: "<", value: 5 });
    expect(limitOf("a__b <= 3")).toEqual({ column: "a__b", op: "<=", value: 3 });        // (as the server writes it: study_edit.rename_column)
    expect(renameNames("miss distance < 5", { "miss distance": "miss" })).toBe("miss < 5");
    for (const x of ["a - b < 5", "a * 2 < 5", "a < b", "abs(a) < 5", "a + b", "a < 5 and b < 3"]) expect(limitOf(x)).toBeNull();
  });
});
