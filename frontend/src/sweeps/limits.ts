/* R48-A4: the goal's limits that belong on a chart's axis - a chart of a column the goal limits (an output, a
   parameter, a new column) or of a condition's worst case (#cN.worst) draws each limit there as a line. */
import type { Col, Condition } from "./model";

export interface AxisLimit { value: number; op: "<=" | "<" | ">=" | ">"; text: string }

const PLAIN = new Set(["<=", "<", ">=", ">"]);

/** The limits of `conditions` (the active goal's) on the axis of column `name`; `col` is that column of the answer
 *  (a condition's worst case says which condition it is). A limit "one of these values" has no line. */
export function limitsOn(conditions: Condition[], name: string, col?: Col): AxisLimit[] {
  const out: AxisLimit[] = [];
  conditions.forEach((c, i) => {
    if (c.in || !PLAIN.has(c.op) || !Number.isFinite(c.value)) return;
    const mine = c.column === name || (col?.part === "worst" && col.condition === i);
    if (mine) out.push({ value: c.value, op: c.op as AxisLimit["op"], text: `${c.op} ${c.value}` });
  });
  return out;
}
