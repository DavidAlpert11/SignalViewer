/* What a person picked - ticked, open, kept or left out of the picture - is a combination: its values, never its place in an
   answer. The view holds places (every plot reads them), so each choice is written down by its values as it is made, and
   the places are found again in every new answer (a round came back: the 5th combination is another one). */
import type { SetColumns } from "./api";
import { setIds } from "./groups";
import type { Answer, View } from "./model";

const idsAt = (a: Answer, at: number[]): string[] => { const ids = setIds(a); return at.filter((i) => i < ids.length).map((i) => ids[i]); };

/** What these combinations are, by each input's values: sent beside their numbers, so that a request never means another one's. */
export function columnsOf(a: Answer | null | undefined, sets: number[]): SetColumns {
  return Object.fromEntries((a?.sets ?? []).filter((c) => c.group === "param").map((c) => [c.name,
    sets.map((i) => (c.kind === "cat" ? c.labels?.[c.values[i]] ?? null : Number.isFinite(c.values[i]) ? c.values[i] : null))]));
}

/** The view after a change made on answer `a`: what changed in it, by its values too. */
export function named(v: View, was: View, a: Answer | null): View {
  if (!a) return v;
  let n = v;
  if (v.rerun !== was.rerun && v.rerunIds === was.rerunIds) {
    // (ticked, and not in this answer - its round is not counted now: it stays ticked, unless all are unticked)
    const here = new Set(setIds(a)), away = v.rerun.length || was.rerun.length === 0 ? (was.rerunIds ?? []).filter((x) => !here.has(x)) : [];
    n = { ...n, rerunIds: [...away, ...idsAt(a, v.rerun)] };
  }
  if (v.pinned !== was.pinned) n = { ...n, pinnedId: v.pinned === null ? undefined : idsAt(a, [v.pinned])[0] };
  if (v.scope !== was.scope && v.scope.steps.some((s) => !s.ids)) n = { ...n, scope: { ...v.scope, steps: v.scope.steps.map((s) => (s.ids ? s : { ...s, ids: idsAt(a, s.sets) })) } };
  return n;
}

/** The view as a new answer lands: each choice at its place there. `old`: the answer it was made on (a study of before the values were kept). */
export function landed(v: View, old: Answer | null, now: Answer): View {
  const at = new Map(setIds(now).map((id, i) => [id, i])), find = (ids: string[]) => ids.flatMap((x) => at.get(x) ?? []);
  const rerunIds = v.rerunIds ?? (old ? idsAt(old, v.rerun) : undefined), pinnedId = v.pinnedId ?? (old && v.pinned !== null ? idsAt(old, [v.pinned])[0] : undefined);
  const same = (x: number[], y: number[]) => x.length === y.length && x.every((p, i) => p === y[i]);
  const rerun = rerunIds ? find(rerunIds) : v.rerun, pinned = v.pinned === null || pinnedId === undefined ? v.pinned : at.get(pinnedId) ?? null;
  const steps = v.scope.steps.map((s) => { const ids = s.ids ?? (old ? idsAt(old, s.sets) : undefined); return ids ? { ...s, ids, sets: find(ids) } : s; });
  return { ...v, rerun: same(rerun, v.rerun) ? v.rerun : rerun, ...(rerunIds?.length || v.rerunIds ? { rerunIds } : {}), pinned, pinnedId: pinned === null ? undefined : pinnedId,
    scope: steps.length ? { ...v.scope, steps } : v.scope };
}
