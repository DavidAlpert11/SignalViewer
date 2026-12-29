/* SWP-5: how big a round is and how many rounds - the arithmetic of the plan in the run bar (components/sweeps/PlanLine.tsx).
   The study keeps combinations (`next.batch`, `start.pick.n`; `next.batch_in: "runs"` says the number was typed as runs) and
   `next.run` with `next.rounds` / `next.runs`; svcore/loop.py makes the rounds by them. */
import { pickOf, setNext, setPick } from "./setup";
import type { Study } from "./studyTypes";

export type End = "round" | "rounds" | "runs" | "converge";
export const endOf = (s: Study): End => s.next?.run ?? "round";
/** A round over this many combinations, with more than one asked for, is advised against (svcore/study_advice.BIG_ROUND). */
export const BIG_ROUND = 60;

/** The number typed for the round that is about to run; null: round 1's way has none (the grid, all of it). */
export function sizeOf(s: Study, first: boolean): number | null {
  if (first) { const p = pickOf(s); return p && p.how !== "all" ? p.n ?? null : null; }
  return laterSize(s);
}
/** The number of the rounds after round 1. */
export const laterSize = (s: Study): number => (s.next?.strategy === "pool" ? s.next.pick?.n : null) ?? s.next?.batch ?? 20;

/** The rounds after round 1 take n combinations. */
export function withLater(s: Study, n: number): Study {
  const out = setNext(s, { batch: n });
  return out.next?.strategy === "pool" ? setNext(out, { pick: { how: out.next.pick?.how === "spread" ? "spread" : "first", n } }) : out;
}

/** n typed in the plan: one number for round 1 and those after it, unless round 1 is set apart. */
export function withSize(s: Study, n: number, o: { first: boolean; apart: boolean }): Study {
  const pick = pickOf(s);
  if (!o.first) return withLater(s, n);
  const out = pick && pick.how !== "all" ? setPick(s, { ...pick, n }) : s;
  return o.apart ? out : withLater(out, n);
}

/** Whether round 1's number is another than the later rounds'. */
export function differs(s: Study): boolean {
  const n = sizeOf(s, true);
  return n !== null && s.next?.batch !== undefined && laterSize(s) !== n;
}

/** A number typed as combinations or as runs -> combinations: as many whole ones as make at least that many runs. */
export const combosFor = (typed: number, unit: "combos" | "runs", per: number): number =>
  Math.max(1, unit === "runs" ? Math.ceil(typed / Math.max(1, per)) : Math.round(typed));

/** Several smaller rounds instead of big ones (the same runs); null: nothing to advise. */
export function smaller(end: End, size: number, rounds: number): { rounds: number | null; size: number } | null {
  if (end === "round" || size <= BIG_ROUND) return null;
  return { rounds: end === "rounds" ? rounds * 4 : null, size: Math.ceil(size / 4) };
}
