/* Why did this signal jump here, drawn: which rows, in what order, over what time, and the line of each. All of it is read off the backend's answer - its groups
   and its bands (svcore/jump_here.py); no time is worked out here, and no order is said: what cannot be told apart is seen as bands that lie over each other. */
import type { JumpCandidate, JumpChange, JumpHere } from "./api";
import { topLines } from "./jumpHere";

/** A piece of a signal, its time told from a jump (svcore/spread.py); null: not measured there. level: the last value before the jump; start: the level while nothing had begun (not of a state or an angle). */
export interface SpreadPiece { t: number[]; y: (number | null)[]; level: number | null; start?: number | null }
/** The curves the answer is drawn on: round the jump, and round the other jumps behind it; turn: of an angle that goes round, a full turn. */
export interface SpreadCurves { drawn: number[]; rows: Record<string, { own: SpreadPiece; behind: SpreadPiece[]; turn: number | null; /** what its samples were (jumpPair.ts) */ read?: number | null }> }
export interface SpreadRow { id: string; name: string; change: JumpChange; /** null: the signal asked about */ of: JumpCandidate | null; /** the others of the same entry */ more: JumpCandidate[] }

const PLACE = { before: 0, with: 1, cannotTell: 1, after: 2 } as const;
/** The rows in the order of time, the one asked about among them. */
export function spreadRows(r: JumpHere): SpreadRow[] {
  if (!r.jump) return [];
  const rows: SpreadRow[] = [{ id: r.about.id, name: r.about.name, change: r.jump, of: null, more: [] },
    ...topLines(r).map(({ head, more }) => ({ id: head.id, name: head.name, change: head.change, of: head, more }))];
  const place = (x: SpreadRow) => (x.of ? PLACE[x.of.group] : 1);
  return rows.sort((x, y) => place(x) - place(y) || x.change.t - y.change.t || x.change.hi - y.change.hi);
}

/** The seconds to draw, told from the jump: all the bands, with room to see what was before and what came of it. A rise counts only as far as the bands do:
 *  one of a minute would press them all into one line. No jump: twice the stretch that was asked about, told from its middle. */
export function spreadWindow(r: JumpHere, rows: SpreadRow[]): [number, number] {
  if (!r.jump) { const w = r.stretch[1] - r.stretch[0]; return [-w, w]; }
  const at = r.jump.t, lo = Math.min(...rows.map((x) => x.change.lo)) - at, hi = Math.max(...rows.map((x) => x.change.hi)) - at;
  // (all in one sample: then the samples' own time, or a part of what was looked at)
  const all = hi - lo || Math.max(...rows.map((x) => x.change.hi - x.change.lo)) || (r.looked?.seconds ?? 1) / 10;
  const risen = Math.min(Math.max(...rows.map((x) => x.change.t + x.change.rise)) - at, hi + all);
  return [lo - 0.5 * all, Math.max(hi + 0.8 * all, risen + 0.3 * all)];
}

/** The other jumps to lay behind, and what they are: of a state only those between the same two values - any others are other levels, and tell nothing of this one. */
export function behindOf(r: JumpHere): { at: number[]; state: boolean } {
  const j = r.jump, others = (r.others?.jumps ?? []).filter((x) => !x.asked), state = j?.kind === "state";
  return { at: (state ? others.filter((x) => x.before === j!.before && x.after === j!.after) : others).map((x) => x.t), state };
}

/** Two levels with as many digits as tell them apart, by two digits of what lies between them: never "32.4 → 32.4". */
export function levelDigits(a: number, b: number): number {
  const big = Math.max(Math.abs(a), Math.abs(b)), apart = Math.abs(a - b);
  return !big || !apart ? 4 : Math.min(15, Math.max(4, Math.floor(Math.log10(big)) - Math.floor(Math.log10(apart)) + 2));
}

/** The levels of a row as its curve has them: an answer counts an angle's turns from where the recording begins, the picture from what was recorded here. */
export function levelsOf(x: JumpChange, c: SpreadCurves["rows"][string] | undefined): [number, number] {
  const off = c?.turn && c.own.level !== null ? c.turn * Math.round((x.before - c.own.level) / c.turn) : 0;
  return [x.before - off, (x.kind === "spike" ? x.before + x.size : x.after) - off];
}

/** How far up a piece laid behind is moved, to start where the row's own curve does. */
export const laidBy = (c: SpreadCurves["rows"][string], p: SpreadPiece): number => (c.own.start == null || p.start == null ? 0 : c.own.start - p.start);

/** The smallest and the largest of a row inside the window: of its own curve - what is laid behind would press it flat -, of a state or an angle of them all, for there each level is a value. */
export function rangeOf(c: SpreadCurves["rows"][string], a: number, b: number, all: boolean): [number, number] {
  let lo = Infinity, hi = -Infinity;
  for (const p of all || c.turn ? [c.own, ...c.behind] : [c.own]) p.y.forEach((v, k) => { if (v !== null && (p.t[k] >= a && p.t[k] <= b || p.t[k] < a && !(p.t[k + 1] <= a) || p.t[k] > b && !(p.t[k - 1] >= b))) { lo = Math.min(lo, v); hi = Math.max(hi, v); } });
  return hi > lo ? [lo, hi] : Number.isFinite(lo) ? [lo - 1, lo + 1] : [0, 1];
}

/** Something laid behind goes beyond its row, and is cut at the edge. */
export const cutOf = (c: SpreadCurves["rows"][string], a: number, b: number, [lo, hi]: [number, number]): boolean => {
  const room = (hi - lo) * 8 / 84;
  return c.behind.some((p) => { const by = laidBy(c, p); return p.y.some((v, k) => v !== null && p.t[k] >= a && p.t[k] <= b && (v + by > hi + room || v + by < lo - room)); });
};

/** The line of a piece in a box of 1000 x 100, moved up by `by`; held: a value stays until the next one. A sample between two gaps is a line of no length: its round ends are its dot. */
export function pathOf(p: SpreadPiece, a: number, b: number, [lo, hi]: [number, number], held: boolean, by = 0): string {
  const X = (t: number) => (((t - a) / (b - a)) * 1000).toFixed(2), Y = (v: number) => (92 - ((v + by - lo) / (hi - lo)) * 84).toFixed(2);
  let d = "", on = false, last = 0;
  p.t.forEach((t, i) => {
    const v = p.y[i];
    if (v === null) { on = false; return; }
    const alone = !on && (i + 1 >= p.t.length || p.y[i + 1] === null);
    d += !on ? `M${X(t)} ${Y(v)}${alone ? "h0" : ""}` : held ? `H${X(t)}V${Y(v)}` : `L${X(t)} ${Y(v)}`;
    on = true; last = t;
  });
  return held && on && last < b ? `${d}H1000` : d;
}

/** ... and the samples that stand between two gaps alone, to be drawn once more as dots one can see: as thin as the line they were lost on the edge of a band. */
export const lonesOf = (p: SpreadPiece, a: number, b: number, range: [number, number]): string =>
  pathOf({ ...p, y: p.y.map((v, i) => ((i && p.y[i - 1] !== null) || (i + 1 < p.y.length && p.y[i + 1] !== null) ? null : v)) }, a, b, range, false);

/** Round moments for the axis under the rows, a few of them. */
export function spreadTicks(from: number, to: number, most = 6): number[] {
  const raw = (to - from) / most, p = 10 ** Math.floor(Math.log10(raw)), step = [1, 2, 5, 10].map((m) => m * p).find((s) => s >= raw * 0.999)!;
  const out: number[] = [];
  for (let k = Math.ceil(from / step); k * step <= to; k++) out.push(Number((k * step).toPrecision(12)));
  return out;
}
