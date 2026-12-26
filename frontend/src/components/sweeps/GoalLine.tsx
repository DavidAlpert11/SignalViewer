/* The goal's live answer in Columns, one line: how many hold, the best, and the way to Results (SX6). */
import { useT } from "../../i18n";
import { bestIndex } from "../../sweeps/best";
import { heldOf, whereMeasured } from "../../sweeps/coverage";
import { onStudy } from "../../sweeps/keptStudies";
import { labelOf } from "../../sweeps/scales";
import { useSweeps, type Study } from "../../sweeps/state";
import { setColumns } from "../../sweeps/view";

/** The Goal step's live answer, one line: how many hold, the best goal, and the way to Results (SX6). */
export default function GoalLine({ study, link = true }: { study: Study; link?: boolean }) {
  const t = useT(), tried = useSweeps(onStudy);              // (a study counts what was run, beside all that was typed: 5 of the 16 tried, of 12,832)
  const a = study.answer, q = study.question;
  if (!a) return null;
  const best = bestIndex(study), part = whereMeasured(study);
  const cols = setColumns(study), g = cols.get("#goal");
  return (
    <div className="sw-answer sw-goal-count sw-best-line" aria-live="polite" data-testid="sw-best-line">
      {q.conditions.length
        ? <span className="sw-answer-n">{heldOf(study).toLocaleString()} <span>{t(tried ? "swOfTriedHold" : "swOfSetsHold", { n: a.counts.sets.toLocaleString() })}{!!a.counts.unknown && <> · {t("swNotKnown", { k: a.counts.unknown.toLocaleString() })}</>}{part && <>, {t("ecHoldWhere", { h: part.holds.join(" + ") })}</>}</span></span>
        : <span className="sw-no-goal hint" data-testid="sw-no-goal" data-n={a.counts.sets}>{t("swNoGoalYet", { n: a.counts.sets.toLocaleString() })}</span>}
      {best >= 0 && g && q.goal && <span className="sw-best-val"> · {q.objectives.length > 1
        // several goals: the one ranked first by all of them, each with its number - "best energy" would be the first goal's, which is lower elsewhere
        ? <>★ <b><bdi dir="ltr">{q.objectives.map((o, k) => { const c = k ? cols.get(`#obj${k}`) : g; return c ? `${o.column} ${labelOf(c, c.values[best])}` : ""; }).filter(Boolean).join(", ")}</bdi></b></>
        : <>{t("swBestIs", { c: q.goal.column })} <b>{labelOf(g, g.values[best])}</b></>}</span>}
      {link && <>{" "}<button className="linklike" data-go="results" onClick={() => useSweeps.getState().setView({ step: "results" })}>{t("swToResults")}</button></>}
    </div>
  );
}
