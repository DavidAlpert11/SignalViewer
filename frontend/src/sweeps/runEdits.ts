/* RN-2 (the owner, 2026-12-23: "show a table of the parameters that are about to run in the round, and maybe let the user
   edit it"): the user's changes to the round about to be sent, kept in the study file (`next.edited_runs`) - by the
   run's number, for this round and this proposal only. The server proposes the round, puts the changes in and checks
   them (svcore/round_edit.py); here they are written, each one an edit of the study (one Undo). */
import type { EditedRuns, RoundRow, RoundTable, Study } from "./studyTypes";

type Cell = number | string | null;

/** A cell as typed: a number when it is one, null when it is empty. */
export function cellValue(text: string): Cell {
  const t = text.trim();
  return !t ? null : Number.isFinite(Number(t)) ? Number(t) : t;
}

/** The changes made on this proposal (those of another one are not used: a new change begins anew). */
const of = (s: Study, t: Pick<RoundTable, "round" | "proposal">): EditedRuns => {
  const e = s.next?.edited_runs;
  return e && e.round === t.round && e.proposal === t.proposal ? structuredClone(e) : { round: t.round, proposal: t.proposal };
};

export function writeEdits(s: Study, e: EditedRuns | null): Study {
  const next = { ...(s.next ?? {}) };
  delete next.edited_runs;
  if (e) {
    const x: EditedRuns = { round: e.round, proposal: e.proposal };
    const set = Object.fromEntries(Object.entries(e.set ?? {}).filter(([, v]) => Object.keys(v).length));
    if (Object.keys(set).length) x.set = set;
    if (e.off?.length) x.off = [...new Set(e.off)].sort((a, b) => a - b);
    if (e.on?.length) x.on = [...new Set(e.on)].sort((a, b) => a - b);
    if (e.add?.length) x.add = e.add;
    if (x.set || x.off || x.on || x.add) next.edited_runs = x;
  }
  return { ...s, next };
}

/** One value of a run. Typed back to what was proposed, it is no change (the server drops it from the counts). */
export function setCell(s: Study, t: RoundTable, r: RoundRow, column: string, v: Cell): Study {
  const e = of(s, t), i = r.n - t.last - 1;
  if (r.added && e.add?.[i]) e.add[i] = { ...e.add[i], values: { ...e.add[i].values, [column]: v } };
  else {
    const mine = { ...(e.set?.[String(r.n)] ?? {}), [column]: v };
    if (r.was && column in r.was && r.was[column] === v) delete mine[column];
    e.set = { ...(e.set ?? {}), [String(r.n)]: mine };
  }
  return writeEdits(s, e);
}

/** The runs of the page that will not be sent, as the study says it now. */
export function offOf(s: Study | null | undefined, t: RoundTable): Set<number> {
  const e = s ? of(s, t) : undefined, on = new Set(e?.on ?? []);
  return new Set([...(e?.off ?? []), ...t.rows.filter((r) => r.ran !== undefined && !on.has(r.n)).map((r) => r.n)]);
}
export function tick(s: Study, t: RoundTable, n: number, on: boolean): Study {
  const e = of(s, t);
  // one a round not counted ran already is off by itself: its tick is what is kept
  const list = t.rows.find((r) => r.n === n)?.ran !== undefined ? "on" : "off", left = (e[list] ?? []).filter((x) => x !== n);
  e[list] = on === (list === "on") ? [...left, n] : left;
  return writeEdits(s, e);
}

/** A run added at the end: a copy of one, or empty. */
export function addRun(s: Study, t: RoundTable, from?: RoundRow): Study {
  const e = of(s, t);
  e.add = [...(e.add ?? []), { ...(from && t.tables.length ? { table: from.table } : {}), values: { ...(from?.values ?? {}) } }];
  return writeEdits(s, e);
}

/** A run added by hand taken away; the ones after it move up. */
export function removeRun(s: Study, t: RoundTable, n: number): Study {
  const e = of(s, t), i = n - t.last - 1;
  if (!e.add?.[i]) return s;
  e.add = e.add.filter((_, k) => k !== i);
  e.off = (e.off ?? []).filter((x) => x !== n).map((x) => (x > n ? x - 1 : x));
  return writeEdits(s, e);
}
