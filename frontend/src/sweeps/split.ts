/* Split by (owner's spec 2026-11-02): a condition studied value by value. The values shown, and
   each value's answer in short - how many sets hold, the best value and set, and which sets hold
   (their ids, for a group of each value). Shared by the results' bar, the groups and the report. */
import { called } from "./naming";
import { sweepApi } from "./api";
import { goalsText } from "./coverage";
import { decodeCol } from "./decode";
import { setIds } from "./groups";
import type { Answer } from "./model";
import { labelOf } from "./scales";
import { wireQuestion, type Study } from "./state";

export interface SplitRow { value: string | number | null; holding: number; sets: number; /** its value (of several goals, each by its name), and the combination; "": no one best for all */ best: string; set: string; holds: string[]; /** some hold, but each was measured at some of the values only: no one best for all */ none: boolean }

/** the values the split shows: those kept in its condition */
export function splitValues(s: Study): (string | number)[] {
  const c = s.columns.find((x) => x.name === s.question.split);
  if (!c) return [];
  const kept = s.question.holdValues[c.name] ?? [];
  return kept.length ? kept : c.values ?? [];
}

/** the split condition, when it is one of this study's conditions */
export const splitColumn = (s: Study): string | null =>
  s.question.split && s.columns.some((c) => c.name === s.question.split && c.role === "hold") ? s.question.split : null;

/** All together, then each value: the answer for it, in short */
export async function splitRows(s: Study): Promise<SplitRow[]> {
  return Promise.all([null, ...splitValues(s)].map(async (v): Promise<SplitRow> => {
    const w = await sweepApi.evaluate(s.tableId, wireQuestion({ ...s, view: { ...s.view, splitValue: v } }), false);
    const a: Answer = { counts: w.counts, conditions: w.conditions, seconds: w.seconds, sets: w.sets.map((c) => decodeCol(c)) };
    const rank = a.sets.find((c) => c.name === "#rank")?.values, goal = a.sets.find((c) => c.name === "#goal")?.values;
    const hold = a.sets.find((c) => c.name === "#holds")?.values;
    const ids = setIds(a);
    let at = -1, r0 = Infinity;
    // (measured in some scenarios only: the best there is is the server's star, or none - as the headline says)
    if (a.counts.where) at = a.counts.star ?? -1;
    else if (rank) for (let i = 0; i < rank.length; i++) if (rank[i] < r0) { r0 = rank[i]; at = i; }
    const params = at < 0 ? {} : Object.fromEntries(a.sets.filter((c) => c.group === "param").map((c) => [c.name, labelOf(c, c.values[at])]));
    const goals = s.question.objectives.flatMap((o, k) => { const c = a.sets.find((x) => x.name === (k ? `#obj${k}` : "#goal")); return c && at >= 0 ? [{ column: o.column, value: c.values[at] }] : []; });
    return { value: v, holding: w.counts.holding, sets: w.counts.sets, none: !!a.counts.where && at < 0 && w.counts.holding > 0,
      best: at >= 0 && goal ? goalsText({ params: {}, goal: Number.isFinite(goal[at]) ? goal[at] : null, goals }) : "–",
      set: at >= 0 ? called(params) : "", holds: hold ? ids.filter((_, i) => hold[i] === 1) : [] };
  }));
}

/** a set is in the re-run list for what is shown now: All together, or this split value */
export function inRerun(s: Study, set: number): boolean {
  const sv = s.view.splitValue;
  if (sv === undefined || sv === null || !s.question.split || !s.answer) return s.view.rerun.includes(set);
  const id = setIds(s.answer)[set];
  return (s.view.rerunSplit ?? []).some((r) => r.id === id && r.value === sv);
}
/** every set in the re-run list: All together and for split values */
export const rerunCount = (s: Study) => s.view.rerun.length + (s.view.rerunSplit?.length ?? 0);
