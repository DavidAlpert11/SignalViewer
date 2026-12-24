import { describe, expect, it } from "vitest";
import { blockers, limitsOn, tightest } from "./limits";
import type { Answer, Col, Condition, GoalVariant } from "./model";

const cond = (column: string, op: Condition["op"], value: number, extra: Partial<Condition> = {}): Condition => ({ column, op, value, mode: "all", ...extra });
const col = (name: string, extra: Partial<Col> = {}): Col => ({ name, kind: "num", values: new Float32Array(), group: "output", ...extra });

describe("tightest", () => {
  it("says of two limits one way the tighter", () => {
    const cs = [cond("t", "<=", 30), cond("a", "<=", 4), cond("t", "<=", 25), cond("t", ">=", 1)];
    expect(tightest(cs).map((c) => c.value)).toEqual([25, 4, 1]);
    expect(tightest(cs, true)).toHaveLength(4);
    expect(tightest([cond("a", "<=", 3), cond("a", "<", 3), cond("a", "<=", 2, { mode: "only" })]).map((c) => c.op)).toEqual(["<", "<="]);
  });
});

// R48-A4: a chart draws the goal's limits on an axis whose column the goal limits
describe("limitsOn", () => {
  const cs = [cond("err", "<=", 5), cond("err", ">=", 1), cond("kp", "<=", 0.25), cond("mode", "==", 0, { in: ["a"] })];
  it("finds every limit on the column", () => {
    expect(limitsOn(cs, "err", col("err")).map((l) => [l.op, l.value])).toEqual([["<=", 5], [">=", 1]]);
    expect(limitsOn(cs, "kp", col("kp", { group: "param" }))).toHaveLength(1);
  });
  it("puts a condition's limit on its worst case", () => {
    expect(limitsOn(cs, "#c2.worst", col("#c2.worst", { group: "condition", part: "worst", condition: 2 })).map((l) => l.value)).toEqual([0.25]);
    expect(limitsOn(cs, "#c2.margin", col("#c2.margin", { group: "condition", part: "margin", condition: 2 }))).toEqual([]);
  });
  it("draws no line for 'one of these values', nor on another column", () => {
    expect(limitsOn(cs, "mode", col("mode"))).toEqual([]);
    expect(limitsOn(cs, "energy", col("energy"))).toEqual([]);
  });
});

// R48-A3 / A6: what blocks when nothing holds - the most freeing limit first, none that frees nothing
describe("blockers", () => {
  const g: GoalVariant = { name: "", conditions: [cond("a", "<=", 1), cond("b", ">=", 2), cond("c", "<=", 3)], combine: "and", optimize: [] };
  const ans = (holding: number): Answer => ({ counts: { sets: 9, holding, complete: 9, combos: 2, rows: 18 }, seconds: 0, sets: [],
    conditions: [{ label: "a <= 1", column: "a", met: 2, dropHolds: 3, firstAt: 1.4 }, { label: "b >= 2", column: "b", met: 5, dropHolds: 0, firstAt: null },
      { label: "c <= 3", column: "c", met: 4, dropHolds: 5, firstAt: 3.2 }] });
  it("orders them by the sets they free", () => {
    expect(blockers(g, ans(0)).map((b) => [b.label, b.drop, b.at, b.op])).toEqual([["c <= 3", 5, 3.2, "<="], ["a <= 1", 3, 1.4, "<="]]);
  });
  it("is empty while a set holds, or with any one of the limits", () => {
    expect(blockers(g, ans(1))).toEqual([]);
    expect(blockers({ ...g, combine: "or" }, ans(0))).toEqual([]);
    expect(blockers(g, null)).toEqual([]);
  });
});
