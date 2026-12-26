/* The combinations (sets), best first: rank and holds (kept in view), then the chosen columns - the inputs, the goal,
   each condition's worst case and margin... Under Data's plot it is the table of the lines shown (its filters, Keep /
   Exclude, Show); in Results it is the ranking, which nothing done in Data changes. A click on a header sorts by it
   (again: the other way, a third time: best first); a click on a row opens the set. It starts with the inputs and what is
   judged; *Every column* has the rest and the ways to choose them. Sets ticked: the line above the rows runs them with a
   recording, runs them again or writes them out. */
import { marked } from "../../i18n/drawn";
import { useMemo, useState } from "react";
import { inRerun as inRerunNow, rerunCount } from "../../sweeps/split";
import { useT, type TKey } from "../../i18n";
import { OUTPUT_AGGS, type SetOp } from "../../sweeps/model";
import { cellOf, labelOf } from "../../sweeps/scales";
import { useSweeps, type Study } from "../../sweeps/state";
import { atColumn, colLabel, withBeside, shortLabel, leanTableColumns, noGoal, setColumns, showKeyOf, tableColumns, tableOptions, tableRows } from "../../sweeps/view";
import { setScreen, useScreen } from "../../sweeps/screen";
import ColumnPicker from "./ColumnPicker";
import { ShowSets } from "./DataParts";
import Ticked from "./Ticked";
import AtPick from "./AtPick";
import { tableOf, togetherOf } from "../../sweeps/readyTables";
import { said, type Conclusion } from "../../sweeps/conclusion";
import { heldOf, noStar, partOf } from "../../sweeps/coverage";
import { bestIndex } from "../../sweeps/best";
import { category } from "../../sweeps/colors";
import { failedConditions, groupMask, maskOfKey, setIds, statuses } from "../../sweeps/groups";

const PAGE = 100;

export default function SetsTable({ study: of, c, ranking = false, title, end }: { study: Study; /** whose ★ and ✓ are marked */ c?: Conclusion | null; ranking?: boolean;
  /** at the start of its line while nothing is ticked, and at its end */ title?: React.ReactNode; end?: React.ReactNode }) {
  const t = useT(), beside = c?.beside_column, whole = c;       // (`c` is a column below)
  // T3.2: how many one step away meet the limits - the conclusion's own count, a column of this table when it is asked for
  const study = useMemo(() => withBeside(of, beside), [of, beside]);
  const { setView } = useSweeps.getState();
  const cols = useMemo(() => setColumns(study), [study]);
  const a = study.answer!;
  const v = study.view;
  const every = useScreen(study.tableId).every || !!v.tableColumns?.length;
  const show = useMemo(() => (every ? tableColumns(study) : leanTableColumns(study)), [study, every]);
  const { at = null } = useScreen(study.tableId), ac = atColumn(study);
  const order = useMemo(() => { const all = tableRows(study, ranking); return ac && at !== null ? all.filter((i) => labelOf(ac, ac.values[i]) === at) : all; }, [study, ranking, ac, at]);
  const [pageWanted, setPage] = useState(0);
  const pages = Math.max(1, Math.ceil(order.length / PAGE));
  const page = Math.min(pageWanted, pages - 1);              // fewer rows now (a filter): the last page
  const rows = order.slice(page * PAGE, (page + 1) * PAGE);
  const holds = cols.get("#holds")!.values;
  const unjudged = noGoal(study);
  const sort = v.tableSort && cols.has(v.tableSort.column) ? v.tableSort : null;
  const sortBy = (c: string) => setView({ tableSort: sort?.column !== c ? { column: c, desc: false } : !sort.desc ? { column: c, desc: true } : null });
  const arrow = (c: string) => (sort?.column === c ? (sort.desc ? " ▼" : " ▲") : "");
  // MF00: each set's status (stripe), its groups (chips), why it fails (the holds cell's tooltip)
  const ids = useMemo(() => setIds(a), [a]);
  const status = useMemo(() => statuses(a, [], ids), [a, ids]);
  const groups = useMemo(() => v.groups ?? [], [v.groups]);
  const masks = useMemo(() => groups.map((g) => groupMask(g, a, ids)), [groups, a, ids]);
  // SX7: the active group's sets marked (a click on a group shows them)
  const activeM = useMemo(() => (v.activeGroup && v.activeGroup !== "all" ? maskOfKey(a, groups, v.activeGroup, v.rerun, [], ids) : null),
    [a, groups, ids, v.activeGroup, v.rerun]);
  const unknown = (i: number) => status[i] === "error" || status[i] === "not_run";          // (no result to judge: neither meets nor fails)
  const why = (i: number) => {
    if (unjudged) return t("swNoGoalCell");
    if (status[i] === "holds") return t("swStatusHolds");
    if (status[i] === "not_run") return t("swStatusNotRun");
    if (status[i] === "error") return t("swStatusError");
    if (status[i] === "virtual") return t("swStatusVirtual");
    const f = failedConditions(a, i);
    return t("swStatusFails", { what: f.map((x) => (x.of > 0 ? t("swFailsKofN", { label: x.label, k: x.failed, n: x.of }) : x.label)).join("; ") });
  };
  const failing = (i: number) => new Set(failedConditions(a, i).map((x) => x.condition));

  const src = togetherOf(study)?.source;
  const ticked = rerunCount(study), part = !!partOf(study), apart = part;      // (each measured in one scenario: "1 of 3" on every row says nothing)
  const best = part || noStar(study) || c?.state === "luck" ? -1 : bestIndex(study), mine = c?.chosen?.now?.set ?? -1;
  // the names as they are per set, also while Data draws a line per run
  const bySet = v.mode === "sets" ? study : { ...study, view: { ...v, mode: "sets" as const } };
  return (
    <div className="sw-sets">
      <div className="sw-sets-bar">
        {title}
        <AtPick study={study} />
        {every ? <>
          {ranking && <ShowSets study={study} />}
          {/* SX5: how the other outputs show per set - next to the table it changes (the goal: Judge each set by) */}
          <label className="sw-agg" title={t("swOutputsPerSetHint")}>{t("swOutputsPerSet")}
            <select value={OUTPUT_AGGS.includes(study.question.outputAgg) ? study.question.outputAgg : "mean"} data-testid="sw-output-agg"
              onChange={(e) => useSweeps.getState().setQuestion({ outputAgg: e.target.value as SetOp })}>
              {OUTPUT_AGGS.map((o) => <option key={o} value={o}>{t(`swAgg_${o}` as TKey)}</option>)}</select></label>
          <ColumnPicker options={tableOptions(t, study)} value={show} onChange={(ids) => setView({ tableColumns: ids })}
            label={t("swColumnsOf", { n: show.length, of: tableOptions(t, study).length })} />
        </> : <button className="linklike sw-every" onClick={() => setScreen(study.tableId, { every: true })}>{t("rvEveryColumn")}</button>}
        {sort && <button className="linklike" onClick={() => setView({ tableSort: null })}>{t("swBestFirst")}</button>}
        {(every || order.length < a.counts.sets) && <span className="hint sw-count">{t("swSetsInTable", { n: order.length.toLocaleString() })}</span>}
        {pages > 1 && <span className="sw-pages">
          <button className="iconbtn" disabled={page === 0} onClick={() => setPage(page - 1)} aria-label={t("swPrevPage")}>‹</button>
          <span className="hint">{t("swPageOf", { a: page + 1, n: pages })}</span>
          <button className="iconbtn" disabled={page >= pages - 1} onClick={() => setPage(page + 1)} aria-label={t("swNextPage")}>›</button>
        </span>}
        {end && <><span className="fr-gap" />{end}</>}
      </div>
      <div className="sw-table-wrap">
        <table className="sw-table sw-sets-table">
          {/* the re-run box, the rank and holds / fails stay in view while the table scrolls sideways */}
          <thead><tr>
            <th className="st st-0" aria-label={t("swRerun")} />
            <th className="st st-1 num sortable" onClick={() => sortBy("#rank")}>{colLabel(t, study, "#rank")}{arrow("#rank")}</th>
            <th className="st st-2 sortable" onClick={() => sortBy("#holds")}>{t("swHoldsCol")}{arrow("#holds")}</th>
            {groups.length > 0 && <th>{t("swGroupsCol")}</th>}
            {show.map((c) => <th key={c} className={`sortable ${c.startsWith("#c") ? "num cond" : c === "#goal" ? "num goal" : cols.get(c)?.kind === "num" ? "num" : ""}`}
              onClick={() => sortBy(c)}>{c === src ? t("tpDtTable") : every ? colLabel(t, bySet, c) : shortLabel(t, bySet, c)}{arrow(c)}</th>)}
          </tr></thead>
          <tbody>
            {rows.map((i) => (
              <tr key={i} className={`${v.pinned === i ? "pinned" : ""}${activeM?.[i] ? " in-group" : ""}${holds[i] === 1 && !unjudged ? " holds" : ""} status-${unjudged ? "none" : status[i]}`} data-status={status[i]} data-best={i === best ? 1 : undefined} data-chosen={i === mine ? 1 : undefined} onClick={() => setView({ pinned: i })}>
                <td className="st st-0" onClick={(e) => e.stopPropagation()}>
                  <input type="checkbox" title={t("rvTickTip")} aria-label={t(study.studyTable ? "swRerunThis" : "rvTickIt")} checked={inRerunNow(study, i)}
                    onChange={() => useSweeps.getState().toggleRerun(i)} />
                </td>
                <td className="st st-1 num" title={i === mine ? t("rvChosenMark") : undefined}>{labelOf(cols.get("#rank")!, cols.get("#rank")!.values[i])}</td>
                <td className={`st st-2 ${unjudged || unknown(i) || (part && holds[i] !== 1) ? "muted" : holds[i] === 1 ? "ok" : "bad"}`} title={why(i)}>{status[i] === "virtual" ? "≈" : unjudged || unknown(i) || (part && holds[i] !== 1) ? "–" : holds[i] === 1 ? "✓" : "✗"}</td>
                {groups.length > 0 && <td className="sw-chips">{groups.map((g, k) => masks[k][i]
                  ? <span key={g.id} className="sw-chip" style={{ background: category(g.color) }} title={g.name}>{g.name}</span> : null)}</td>}
                {show.map((c) => {
                  const cov = cols.get("#covered");
                  const col = cols.get(c)!, val = col.values[i];
                  // the condition this set fails: its cells marked (worst, margin, passed)
                  const neg = (col.part === "margin" && val < 0) || (col.condition != null && status[i] === "fails" && failing(i).has(col.condition));
                  const text = c === "#covered" ? marked`\u2066${val} / ${a.counts.combos}\u2069` : c === "#beside" ? (Number.isFinite(val) ? t("rhOf", { n: beside!.hold[i], of: beside!.run[i] }) : "–") : c === "#pareto" ? (val === 1 ? (cols.get("#knee")?.values[i] === 1 && cols.get("#first")?.values[i] !== 1 ? `◆ ${t("swKneeCol")}` : "◆") : "") : c === src ? tableOf(study, i) : cellOf(col, i);
                  // SC: a set that missed scenarios - its goal is over the ones it ran, said ("3 of 6 scenarios")
                  const part = !apart && col.group === "goal" && cov && cov.values[i] < a.counts.combos && Number.isFinite(val)
                    ? t("scOfCombos", { k: cov.values[i], n: a.counts.combos }) : "";
                  return <td key={c} className={`${col.kind === "num" ? "num" : ""}${neg ? " bad" : ""}${part ? " sw-partial" : ""}`} title={part ? (whole?.partly?.[i] ? said(t, whole?.partly[i]) : part) : undefined}>
                    {text}{part && <span className="hint sw-partial-of"> ({cov!.values[i]}/{a.counts.combos})</span>}</td>;
                })}
              </tr>
            ))}
          </tbody>
        </table>
        {!order.length && <p className="empty-note" data-empty="shown">{showKeyOf(study) === "holds" && !heldOf(study) ? t("dvNoneHold") : t("swNoSetsShown")}{" "}
          <button className="linklike" onClick={() => useSweeps.getState().setView({ filters: {}, filterTab: {}, show: "all", onlyHolding: false, scope: { key: "", steps: [] } })}>{t("dvShowAll")}</button></p>}
      </div>
      {/* at the foot: nothing above it changes its place when a row is ticked */}
      {ticked > 0 && <div className="sw-ticked-foot"><Ticked study={study} n={ticked} /></div>}
    </div>
  );
}
