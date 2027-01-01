/* Why did this signal jump here, drawn: which rows, in what order, and where the one line may step from one to the next. All of it is read off the backend's
   answer - its groups and its bands (svcore/jump_here.py); no time is worked out here. An order that is not known is a band, never a step. */
import type { JumpCandidate, JumpChange, JumpHere } from "./api";
import { topLines } from "./jumpHere";

export interface SpreadRow { id: string; name: string; change: JumpChange; /** null: the signal asked about */ of: JumpCandidate | null; /** the others of the same entry */ more: JumpCandidate[] }

/** Surely in this order: by the group beside the jump; of two others by their bands - and one written at the very sample the other is first seen to have moved is the same moment. */
function before(x: SpreadRow, y: SpreadRow): boolean {
  if (!y.of) return x.of!.group === "before";
  if (!x.of) return y.of.group === "after";
  if (x.of.group === "before" && y.of.group === "after") return true;
  const a = x.change, b = y.change;
  const entry = a.lo === a.hi || b.lo === b.hi;
  return a.hi <= b.lo && !(entry && (a.hi === b.hi || a.hi === b.lo));
}

/** The rows in the order of time, the one asked about among them: after what moved before it, with it or cannot be told. */
export function spreadRows(r: JumpHere): SpreadRow[] {
  const rows: SpreadRow[] = topLines(r).map(({ head, more }) => ({ id: head.id, name: head.name, change: head.change, of: head, more }));
  const early = rows.filter((x) => x.of!.group !== "after"), late = rows.filter((x) => x.of!.group === "after");
  const byTime = (x: SpreadRow, y: SpreadRow) => x.change.t - y.change.t || x.change.hi - y.change.hi;
  return [...early.sort(byTime), { id: r.about.id, name: r.about.name, change: r.jump!, of: null, more: [] }, ...late.sort(byTime)];
}

/** The rows in groups: the line steps from a group to the next only where every one of it surely came before every one after. */
export function steps(rows: SpreadRow[]): SpreadRow[][] {
  const out: SpreadRow[][] = [];
  rows.forEach((x, i) => {
    const cut = i > 0 && rows.slice(0, i).every((a) => rows.slice(i).every((b) => before(a, b)));
    if (!i || cut) out.push([x]);
    else out[out.length - 1].push(x);
  });
  return out;
}

/** The headline's names: those the backend says moved before it more often than chance, in groups as the line steps. Empty: its own sentence is the headline. */
export function headNames(r: JumpHere, groups: SpreadRow[][]): string[][] {
  if (r.short?.said !== "more") return [];
  return groups.map((g) => g.filter((x) => x.of?.tier === 1 && x.of.group === "before").map((x) => x.name)).filter((g) => g.length);
}

/** The seconds to draw, told from the jump: all the beginnings and the rise, and the stretch that was asked about. */
export function spreadWindow(r: JumpHere, rows: SpreadRow[]): [number, number] {
  const at = r.jump!.t, half = (r.stretch[1] - r.stretch[0]) / 2;
  const lo = Math.min(...rows.map((x) => x.change.lo)) - at, hi = Math.max(...rows.map((x) => Math.max(x.change.hi, x.change.t + x.change.rise))) - at;
  const room = 0.3 * (hi - lo);
  return [Math.min(lo - room, -half), Math.max(hi + room, half)];
}
