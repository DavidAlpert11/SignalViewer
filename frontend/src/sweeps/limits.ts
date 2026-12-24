/* R48-A4: the goal's limits that belong on a chart's axis - a chart of a column the goal limits (an output, a
   parameter, a new column) or of a condition's worst case (#cN.worst) draws each limit there as a line. */
import type { Answer, Col, Condition, GoalVariant } from "./model";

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

/** The limits as they are said: of two on one column and one way ("at most 25", "at most 30"), asked of every run, the
 *  tighter - the other adds nothing (the page for the boss: boss_page.tightest). `any`: one is enough, so each says something. */
export function tightest(conditions: Condition[], any = false): Condition[] {
  const way = (c: Condition): number => (c.in || (c.mode ?? "all") !== "all" || !PLAIN.has(c.op) ? 0 : c.op[0] === "<" ? -1 : 1), out: Condition[] = [];
  for (const c of conditions) {
    const w = way(c), k = any || !w ? -1 : out.findIndex((x) => x.column === c.column && way(x) === w);
    if (k < 0) out.push(c);
    else if ((c.value - out[k].value) * w > 0 || (c.value === out[k].value && c.op.length === 1)) out[k] = c;
  }
  return out;
}

interface Blocker { i: number; label: string; op?: string; drop: number; at: number | null }

/** R48-A3 / A6: when no set holds the goal's limits together, the limits that block - each with how many sets would
 *  hold were it the only one dropped and the value at which the first of them holds (the server's, on every set),
 *  the most freeing first. Empty while a set holds, with no limit, or with "any one of" the limits. */
export function blockers(g: GoalVariant, a: Answer | null | undefined): Blocker[] {
  if (!a || !g.conditions.length || a.counts.holding > 0 || a.missed?.whole === 0 || g.combine === "or") return [];
  return a.conditions.map((c, i) => ({ i, label: c.label, op: g.conditions[i]?.op, drop: c.dropHolds ?? 0, at: c.firstAt ?? null }))
    .filter((b) => b.drop > 0).sort((x, y) => y.drop - x.drop);
}

/** a condition the columns' table shows: at least / at most, in every scenario, nothing else */
export const simpleLimit = (c: Condition) => c.mode === "all" && !c.where && !c.in && (c.op === ">=" || c.op === "<=");
