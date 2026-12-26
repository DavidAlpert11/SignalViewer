/* Rule W, the one small table people looked for: who (the chosen one, the best, the second) at each value of the assumption that
   hurts most - or, for ready tables measured in one scenario each, each table at each scenario. The server's numbers in their
   places, once: Results and the page for the boss draw the same (SmallTable.tsx; svcore/sweep/boss_page.py). */
import { marked } from "../i18n/drawn";
import type { TFn, TKey } from "../i18n";
import { chosenApart, markOf, starOf, val, type Conclusion } from "./conclusion";
import { goalsText } from "./coverage";
import type { ConclusionAssumption } from "./model";

export interface SmallCell { text: string; /** the best of its column (★) */ star?: boolean; note?: string; ok: boolean | null; set?: number }
export interface Small { title: string; corner: string; head: { text: string; note?: string }[]; rows: { mark: string; name: string; cells: SmallCell[] }[] }

const cell = (x: { run: boolean; goal: number | null; holds: boolean | null } | null | undefined): SmallCell => (x?.run && x.goal !== null ? { text: val(x.goal), ok: x.holds } : { text: "–", ok: null });

/** The chosen, the best and the second by what is assumed; `a`: the assumption whose card is open. */
export function whoTable(t: TFn, c: Conclusion, goal: string, a?: ConclusionAssumption): Small | null {
  const x = c.tables?.find((y) => y.column === a?.column) ?? c.table, title = t("rvTitleAssume", { goal, c: a?.column ?? x?.column ?? "" });
  const head = (values: (string | number)[], now: string | number | null) => values.map((v) => ({ text: val(v), ...(v === now ? { note: t("rvAssumedAt") } : {}) }));
  if (x && (!a || a.column === x.column)) {
    const best = c.best?.set, mine = c.chosen?.now?.set, star = starOf(c);
    return { title, corner: x.column, head: head(x.values, x.assumed), rows: x.rows.map((r) => ({
      mark: r.who === "chosen" ? (mine === best ? `${star}✓` : "✓") : r.star ? star : String(r.n), name: t(r.who === "best" && star === "○" ? "rvWhoSoFar" : `rvWho_${r.who}` as TKey), cells: r.cells.map(cell) })) };
  }
  if (!a) return null;
  // another assumption's: the same rows from its own values
  const at = [...(a.assumed === null ? [] : [{ value: a.assumed, places: c.places.map((p) => ({ run: true, goal: p.goal, holds: p.holds })), chosen: c.chosen?.now ? { run: true, goal: c.chosen.now.goal, holds: c.chosen.now.holds } : null }]), ...a.values]
    .sort((p, q) => (typeof p.value === "number" && typeof q.value === "number" ? p.value - q.value : 0));
  const mine = chosenApart(c), places = c.places.map((p, i) => ({ p, i })).filter((q) => q.p.set !== mine?.set).slice(0, 2);
  return { title, corner: a.column, head: head(at.map((q) => q.value), a.assumed), rows: [
    ...(mine ? [{ mark: "✓", name: t("rvWho_chosen"), cells: at.map((q) => cell(q.chosen)) }] : []),
    ...places.map(({ p, i }) => ({ mark: markOf(c, p.set, p.n), name: t(p.n === 1 ? (starOf(c) === "○" ? "rvWhoSoFar" : "rvWho_best") : "rvWho_second"), cells: at.map((q) => cell(q.places[i])) }))] };
}

/** Each table at each scenario: how many hold of those measured there, and its best. */
export function tablesTable(t: TFn, c: Conclusion): Small | null {
  const x = c.by_table;
  if (!x || x.rows.length < 2) return null;             // one table: nothing to compare
  const h = x.columns.join(" + "), stem = (v: string | null) => (v ?? "–").replace(/\.[a-z0-9]{2,8}$/i, "");
  const goals = x.rows.flatMap((r) => r.cells).find((q) => q.best?.goals)?.best?.goals;      // (several: the best is of them all together, each with its number)
  return { title: goals ? t("rvByTableTogether", { h: marked`\u2068${h}\u2069`, list: marked`\u2068${goals.map((g) => g.column).join(" + ")}\u2069` }) : t("rvByTable", { h: marked`\u2068${h}\u2069` }), corner: h, head: x.values.map((v) => ({ text: Object.values(v).map(val).join(", ") })),
    rows: x.rows.map((r) => ({ mark: "", name: stem(r.table), cells: r.cells.map((q): SmallCell => (!q.n ? { text: "–", ok: null } : {
      text: q.holding === null ? t("rvByTableAll", { n: q.n }) : t("rvByTableOf", { k: q.holding, n: q.n, p: Math.round(q.pct ?? 0) }), ok: null, ...(q.best ? { note: t("rvByTableBest", { v: q.best.goals ? marked`\u2066${goalsText(q.best)}\u2069` : val(q.best.goal) }), set: q.best.set, star: !!q.star } : {}) })) })) };
}

/** One combination's own row: what it gives at each value of an assumption (the open combination, T7). */
export function rowTable(t: TFn, x: { column: string; assumed: string | number | null; values: (string | number)[]; cells: { run: boolean; goal: number | null; holds: boolean | null }[] }, goal: string): Small {
  return { title: "", corner: x.column, head: x.values.map((v) => ({ text: val(v), ...(v === x.assumed ? { note: t("rvAssumedAt") } : {}) })), rows: [{ mark: "", name: goal === "#score" ? t("cc_score") : goal, cells: x.cells.map(cell) }] };
}
