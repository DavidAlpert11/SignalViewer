import { describe, expect, it } from "vitest";
import { limitsOn } from "./limits";
import type { Col, Condition } from "./model";

const cond = (column: string, op: Condition["op"], value: number, extra: Partial<Condition> = {}): Condition => ({ column, op, value, mode: "all", ...extra });
const col = (name: string, extra: Partial<Col> = {}): Col => ({ name, kind: "num", values: new Float32Array(), group: "output", ...extra });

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
