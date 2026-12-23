/* Results' side: which goal is answered (switch between them here too), how many hold and what was not measured, the
   design choices, and the journal (folded). */
import { lacking, runMissing, runsFromApp } from "../../sweeps/missing";
import { saveStudyDialog } from "./StudyPanel";
import { useT } from "../../i18n";
import { useSweeps, type Study } from "../../sweeps/state";
import { heldOf, leftOutText, missedText, noScenario, partOf } from "../../sweeps/coverage";
import { goalName, goalSummary } from "./GoalsStep";
import { NowShown } from "./DataParts";
import JournalFold from "./JournalFold";
import OptionsTree from "./OptionsTree";

export default function ResultsSide({ study }: { study: Study }) {
  const t = useT();
  const st = useSweeps.getState();
  const q = study.question, v = study.view, a = study.answer;
  const part = partOf(study);          // C4: no set ran in every scenario - what was measured
  return (
    <div className="sw-side-step">
      <label className="sw-field">{t("swGoal")}
        <select value={q.active} onChange={(e) => st.setActiveGoal(Number(e.target.value))}>
          {q.goals.map((g, i) => <option key={i} value={i}>{goalName(t, g, i)}</option>)}
        </select>
      </label>
      <p className="hint">{goalSummary(t, q.goals[q.active])} <button className="linklike" onClick={() => st.setView({ step: "roles" })}>{t("swEditGoal")}</button></p>
      <div className="sw-answer" aria-live="polite">
        {study.evalError ? <p className="sw-error">{study.evalError}</p> : a ? (
          <>
            {/* review C1: with no limit nothing was judged - "45 of 45 hold" read as a pass */}
            {q.conditions.length ? <div className="sw-answer-n">{heldOf(study).toLocaleString()} <span>{t("swOfSetsHold", { n: a.counts.sets.toLocaleString() })}</span></div>
              : <p className="sw-no-goal hint" data-testid="sw-no-goal" data-n={a.counts.sets}>{t("swNoGoalYet", { n: a.counts.sets.toLocaleString() })}</p>}
            {part ? <div className="hint sw-missed-line">{missedText(t, study)}</div>
              : !noScenario(study) && <div className="hint">{t("swCombosEach", { n: a.counts.combos })}</div>}
            {leftOutText(t, study).map((x) => <div key={x} className="hint sw-left-out">{x}</div>)}
            {!part && !!a.counts.failed && <div className="hint sw-failed-sets">{t("swFailedSets", { n: a.counts.failed.toLocaleString() })}
              {runsFromApp() && <>{" "}<button className="linklike sw-run-again" title={t("swRunAgainHint")}
                onClick={() => { void runMissing(study, t, () => saveStudyDialog(t), null, true); }}>{t("swRunAgain")}</button></>}</div>}
            {!part && lacking(a.counts) > 0 && <div className="hint sw-incomplete">{t("swIncomplete", { n: lacking(a.counts).toLocaleString() })}
              {" "}<button className="linklike sw-run-missing" title={t("scRunMissingHint")}
                onClick={() => { void runMissing(study, t, () => saveStudyDialog(t)); }}>{t("scRunMissing")}</button></div>}
          </>
        ) : <p className="hint">{t("swReading")}</p>}
      </div>
      {a && !part && <OptionsTree study={study} />}
      {/* the charts filter with the same brush as Data's plot: what narrows them is said here too */}
      {a && v.center === "charts" && <NowShown study={study} />}
      {/* TR7: the journal (what the report's [[sweep]] tells of the process) - it was the Sweeps Report tab's */}
      <JournalFold study={study} />
    </div>
  );
}
