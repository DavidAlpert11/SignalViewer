/* The controls Data and Results share: what a line (a point of the charts) is, which combinations are on screen, what
   narrows them now. */
import { useT } from "../../i18n";
import { hasFilter } from "../../sweeps/filters";
import { useSweeps, type Study } from "../../sweeps/state";
import { colLabel, noGoal, scopeKey, showKeyOf, showWord } from "../../sweeps/view";

/** One line per combination, or per run. A combination is a choice of the inputs: off until a column is one. `points`:
 *  over the charts, whose marks are the same rows. */
export function LinePer({ study, points = false }: { study: Study; points?: boolean }) {
  const t = useT();
  const k = study.answer?.counts;
  // (a table that has just joined, its answer on its way: the choice stands and can be changed - it jumped to the runs, and a key pressed then was lost)
  const coming = !k && !study.recordings && !study.evalError && study.columns.some((c) => c.role === "param" && !study.question.removed.includes(c.name));
  const sets = !!k || coming, mode = sets ? study.view.mode : "runs";
  if (study.recordings && k && k.sets === k.rows) return null;             // a row is a recording: one way to draw them
  const tab = (id: "sets" | "runs", label: string, n: number | undefined) => (
    <button role="tab" data-tab={id} aria-selected={mode === id} className={mode === id ? "on" : ""} disabled={id === "sets" && !sets}
      title={id === "sets" && !sets ? t("sfLineSetOff") : undefined} onClick={() => useSweeps.getState().setView({ mode: id })}>
      {label}{n !== undefined ? ` · ${n.toLocaleString()}` : ""}</button>
  );
  return (
    <span className="sw-line-per" role="tablist" aria-label={t(points ? "sfPointPer" : "sfLinePer")}>
      {tab("sets", t(points ? "sfPointSet" : "sfLineSet"), k?.sets)}{tab("runs", t(points ? "sfPointRun" : "sfLineRun"), k?.rows ?? (points ? undefined : study.rows))}
    </span>
  );
}

/** Which combinations: all, those that hold, those that fail, a group. */
export function ShowSets({ study }: { study: Study }) {
  const t = useT();
  const a = study.answer!, unjudged = noGoal(study);
  const holds = a.sets.find((c) => c.name === "#holds")?.values;
  let n = 0;
  if (holds) for (let i = 0; i < holds.length; i++) n += holds[i] === 1 ? 1 : 0;
  return (
    <label className="sw-show" title={t("swShowHint")}>{t("sfShowSets")}
      <select value={showKeyOf(study)} onChange={(e) => useSweeps.getState().setView({ show: e.target.value })} aria-label={t("sfShowSets")}>
        <option value="all">{t("swShowAllSets", { n: a.counts.sets.toLocaleString() })}</option>
        {/* review C1: with no limit nothing holds or fails - "–", not "Holds (45)" */}
        <option value="holds" disabled={unjudged}>{t("swShowHolds", { n: unjudged ? "–" : n.toLocaleString() })}</option>
        <option value="fail" disabled={unjudged}>{t("swShowFail", { n: unjudged ? "–" : ((a.counts.judged ?? a.counts.sets) - n).toLocaleString() })}</option>
        {(study.view.groups ?? []).map((g) => <option key={g.id} value={g.id}>{g.name}</option>)}
      </select></label>
  );
}

/** What narrows the picture now: the ranges on the axes, the Keep / Exclude steps, runs left out by an older file. */
export function NowShown({ study }: { study: Study }) {
  const t = useT();
  const st = useSweeps.getState(), v = study.view, left = study.question.exclude.length;
  const filters = Object.entries(v.filters).filter(([, f]) => hasFilter(f));
  const steps = v.scope.key === scopeKey(study) ? v.scope.steps : [], show = showKeyOf(study);
  return (
    <div className="sw-hide-box sw-now-shown">
      <b>{t("swNowShown")}</b>
      {filters.length === 0 && steps.length === 0 && show === "all" && !left && <span className="hint">{t("swRepNothing")}</span>}
      {show !== "all" && <span className="hint">{t("swRepShown", { what: showWord(t, study) })} <button className="linklike" onClick={() => st.setView({ show: "all" })}>{t("dvShowAll")}</button></span>}
      {filters.map(([name]) => (
        <div key={name} className="sw-row"><span>{colLabel(t, study, name)}</span>
          <button className="iconbtn" aria-label={t("swClearFilter")} onClick={() => st.setFilter(name, null)}>×</button></div>
      ))}
      {steps.map((s, i) => <span key={i} className="hint">{t(s.kind === "keep" ? "swRepKept" : "swRepExcluded", { i: i + 1, n: s.sets.length })}</span>)}
      {left > 0 && <span className="hint">{t("swLeftOutN", { n: left })} <button className="linklike" onClick={() => st.setQuestion({ exclude: [] })}>{t("swKeepAll")}</button></span>}
    </div>
  );
}
