/* Step 5's side: which goal is answered (switch between them here too), the answer, what is
   filtered now, the runs left out, and the journal (folded). */
import { runMissing } from "../../sweeps/missing";
import { saveStudyDialog } from "./StudyPanel";
import { useT } from "../../i18n";
import { hasFilter } from "../../sweeps/filters";
import { useSweeps, type Study } from "../../sweeps/state";
import { colLabel, scopeKey } from "../../sweeps/view";
import { heldOf, leftOutText, missedText, noScenario, partOf } from "../../sweeps/coverage";
import { goalName, goalSummary } from "./GoalsStep";
import GroupsPanel from "./GroupsPanel";
import JournalFold from "./JournalFold";
import OptionsTree from "./OptionsTree";
import RoundFilter from "./RoundFilter";

export default function ResultsSide({ study }: { study: Study }) {
  const t = useT();
  const st = useSweeps.getState();
  const q = study.question, v = study.view, a = study.answer;
  const part = partOf(study);          // C4: no set ran in every scenario - what was measured
  const filters = Object.entries(v.filters).filter(([, f]) => hasFilter(f));
  const steps = v.scope.key === scopeKey(study) ? v.scope.steps : [];
  return (
    <div className="sw-side-step">
      <label className="sw-field">{t("swGoal")}
        <select value={q.active} onChange={(e) => st.setActiveGoal(Number(e.target.value))}>
          {q.goals.map((g, i) => <option key={i} value={i}>{goalName(t, g, i)}</option>)}
        </select>
      </label>
      <p className="hint">{goalSummary(t, q.goals[q.active])} <button className="linklike" onClick={() => st.setView({ step: "roles" })}>{t("swEditGoal")}</button></p>
      <RoundFilter study={study} />
      <div className="sw-answer" aria-live="polite">
        {study.evalError ? <p className="sw-error">{study.evalError}</p> : a ? (
          <>
            {/* review C1: with no limit nothing was judged - "45 of 45 hold" read as a pass */}
            {q.conditions.length ? <div className="sw-answer-n">{heldOf(study).toLocaleString()} <span>{t("swOfSetsHold", { n: a.counts.sets.toLocaleString() })}</span></div>
              : <p className="sw-no-goal hint" data-testid="sw-no-goal" data-n={a.counts.sets}>{t("swNoGoalYet", { n: a.counts.sets.toLocaleString() })}</p>}
            {part ? <div className="hint sw-missed-line">{missedText(t, study)}</div>
              : !noScenario(study) && <div className="hint">{t("swCombosEach", { n: a.counts.combos })}</div>}
            {leftOutText(t, study).map((x) => <div key={x} className="hint sw-left-out">{x}</div>)}
            {!part && a.counts.complete < a.counts.sets && <div className="hint sw-incomplete">{t("swIncomplete", { n: (a.counts.sets - a.counts.complete).toLocaleString() })}
              {" "}<button className="linklike sw-run-missing" title={t("scRunMissingHint")}
                onClick={() => { void runMissing(study, t, () => saveStudyDialog(t)); }}>{t("scRunMissing")}</button></div>}
            {!part && a.conditions.map((c, i) => <div key={i} className="hint"><bdi dir="ltr">{c.label}</bdi>: {t("swMetBy", { n: c.met })}</div>)}
          </>
        ) : <p className="hint">{t("swReading")}</p>}
      </div>
      {a && <GroupsPanel study={study} />}
      {a && !part && <OptionsTree study={study} />}
      <div className="sw-hide-box">
        <b>{t("swNowShown")}</b>
        {filters.length === 0 && steps.length === 0 && <span className="hint">{t("swRepNothing")}</span>}
        {filters.map(([name]) => (
          <div key={name} className="sw-row"><span>{colLabel(t, study, name)}</span>
            <button className="iconbtn" aria-label={t("swClearFilter")} onClick={() => st.setFilter(name, null)}>×</button></div>
        ))}
        {steps.map((s, i) => <span key={i} className="hint">{t(s.kind === "keep" ? "swRepKept" : "swRepExcluded", { i: i + 1, n: s.sets.length })}</span>)}
        {q.exclude.length > 0 && <span className="hint">{t("swLeftOutN", { n: q.exclude.length })} <button className="linklike" onClick={() => st.setQuestion({ exclude: [] })}>{t("swKeepAll")}</button></span>}
      </div>
      {/* TR7: the journal (what the report's [[sweep]] tells of the process) - it was the Sweeps Report tab's */}
      <JournalFold study={study} />
    </div>
  );
}
