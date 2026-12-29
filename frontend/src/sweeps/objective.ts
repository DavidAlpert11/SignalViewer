/* SM-E17 (owner, 2026-12-22): several outputs to optimise, each with a weight, as the study file keeps them -
   `objective: {expr, sense: "min", terms, made}`: `expr` is made from the terms, so whatever ranks the sets (the loop,
   the genetic algorithm, an older app) aims at the same thing as Results. The same text as svcore/objective.py makes;
   `made` tells an expression written by hand since (then it is the goal, not the terms). Pure functions. */
import { ref } from "./colRef";
import type { Objective } from "./model";

export interface Term { column: string; direction: "min" | "max"; weight: number;
  /** the output's scale: best .. worst, measured once by the server on the runs that meet the limits */
  lo?: number; hi?: number;
  /** a formula column: its formula, in brackets */
  expr?: string }
export interface StudyObjective { expr: string; sense: "min" | "max"; terms?: Term[]; made?: string;
  /** the whole front of the terms is looked for, not the one best by their weights (absent: one best) */ front?: boolean }

const NONE: StudyObjective = { expr: "", sense: "min" };
const short = (v: number) => String(+v.toPrecision(6));
export const scaled = (t: { lo?: number; hi?: number }): t is { lo: number; hi: number } =>
  typeof t.lo === "number" && typeof t.hi === "number" && t.hi > t.lo;

/** The weighted outputs; [] for one column or an expression written by hand. */
export const termsOf = (o: StudyObjective | undefined): Term[] =>
  (o?.terms && o.terms.length >= 2 && o.made === o.expr ? o.terms : []);

export function expression(terms: Term[]): string {
  const ws = terms.map((t) => (Number.isFinite(t.weight) ? Math.max(0, t.weight) : 1)), sum = ws.reduce((a, b) => a + b, 0);
  return terms.map((t, i) => {
    const w = sum > 0 ? ws[i] / sum : 1 / terms.length, x = `(${t.expr ?? ref(t.column)})`, max = t.direction === "max";
    if (!scaled(t)) return `${short(max ? -w : w)} * ${x}`;
    return max ? `${short(w)} * (${t.hi} - ${x}) / ${t.hi - t.lo}` : `${short(w)} * (${x} - ${t.lo}) / ${t.hi - t.lo}`;
  }).join(" + ");
}

/** What to optimise as the study keeps it: nothing, one column (as always), or the weighted sum. */
export function objectiveOf(terms: Term[], front?: boolean): StudyObjective {
  if (!terms.length) return { ...NONE };
  if (terms.length === 1) return { expr: terms[0].expr?.replace(/^\((.*)\)$/s, "$1") ?? ref(terms[0].column), sense: terms[0].direction };
  const made = expression(terms);
  return { expr: made, sense: "min", terms, made, ...(front ? { front } : {}) };
}

/** A question's objective from a term, and back (the table's Goal has no word for a term's formula: the column's). */
export const asObjective = (t: Term): Objective => ({ column: t.column, direction: t.direction, weight: t.weight, ...(scaled(t) ? { lo: t.lo, hi: t.hi } : {}) });

/** Each weight's part of the whole. */
export const shareOf = (ws: number[], i: number): number => { const s = ws.reduce((a, b) => a + Math.max(0, b), 0); return s > 0 ? Math.max(0, ws[i]) / s : 1 / (ws.length || 1); };
