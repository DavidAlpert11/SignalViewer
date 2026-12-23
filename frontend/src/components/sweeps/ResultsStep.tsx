/* Results (SF, owner 2026-12-23): where it is decided - the best set first, the ranking, why the others fail, the charts,
   Decide. No plot of the lines and no filters here: those are Data's, and nothing done there changes this page's order. */
import { useT } from "../../i18n";
import { heldOf, partOf } from "../../sweeps/coverage";
import { goFlow } from "../../sweeps/goFlow";
import { useRunsOnScreen } from "../../sweeps/runsOnScreen";
import { showPareto } from "../../sweeps/showPareto";
import { useSweeps, type Study } from "../../sweeps/state";
import AcrossView from "./AcrossView";
import BestSet from "./BestSet";
import CenterTabs from "./CenterTabs";
import { LinePer } from "./DataParts";
import Desk from "./Desk";
import { Blockers, GoalsCompare } from "./GoalsStep";
import { ComputedStrip } from "./Places";
import SetsTable from "./SetsTable";
import SplitBar from "./SplitBar";

export default function ResultsCenter({ study }: { study: Study }) {
  const t = useT();
  const v = study.view, a = study.answer;
  useRunsOnScreen(study);                    // the charts of a line per run
  const split = study.question.split && study.columns.some((c) => c.name === study.question.split && c.role === "hold");
  return (
    <>
      <ComputedStrip study={study} place="results" />
      <BestSet study={study} />
      {split && <SplitBar study={study} />}
      <CenterTabs study={study} />
      {!a ? <p className="empty-note">{study.evalError || t("swReading")}</p>
        : v.center === "charts" ? <><LinePer study={study} points /><Desk study={study} /></>
        : v.center === "across" ? <AcrossView study={study} /> : <Ranking study={study} />}
    </>
  );
}

function Ranking({ study }: { study: Study }) {
  const t = useT();
  const q = study.question, g = q.goals[q.active];
  return (
    <>
      <WhyOthers study={study} />
      {q.goals.length > 1 && <details className="sw-results-fold sw-compare-fold"><summary>{t("swGoalsCompare")}</summary><GoalsCompare study={study} /></details>}
      {g.optimize.length > 1 && <p className="sw-row"><button className="linklike sw-to-tradeoff" onClick={() => showPareto(study)}>{t("sfTradeOff")}</button></p>}
      <SetsTable study={study} ranking />
    </>
  );
}

/** Which limit stops the sets that fail: how many break each, and how many more would hold without it. Open by itself
 *  when none holds - then it is the answer. */
function WhyOthers({ study }: { study: Study }) {
  const t = useT();
  const a = study.answer!, held = heldOf(study), of = a.counts.sets, fail = of - held;
  if (!a.conditions.length || !fail || partOf(study)) return null;
  const see = () => { useSweeps.getState().setView({ show: "fail" }); goFlow("data"); };
  return (
    <details className="sw-results-fold sw-why-others" open={held === 0 || undefined} data-testid="sw-why-others">
      <summary>{t("sfWhyOthers", { n: fail.toLocaleString() })}</summary>
      <Blockers study={study} />
      <ul>{a.conditions.map((c, i) => (
        <li key={i}><bdi dir="ltr">{c.label}</bdi>: {t("sfWhyBroken", { n: (of - c.met).toLocaleString(), of: of.toLocaleString() })}
          {held > 0 && !!c.dropHolds && c.dropHolds > held && <span className="hint"> · {t("sfWhyAlone", { n: (c.dropHolds - held).toLocaleString() })}</span>}</li>
      ))}</ul>
      <button className="linklike" onClick={see}>{t("sfWhySee")}</button>
    </details>
  );
}
