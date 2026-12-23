/* Back / Next at the foot of a table's step panels (the steps themselves: FlowNav). */
import { useT } from "../../i18n";
import { useApp } from "../../store";
import { flowStep, flowSteps } from "../../sweeps/flow";
import { runStepOf } from "../../sweeps/goFlow";
import { useSweeps, type Study } from "../../sweeps/state";
import { flowTitle, goFlow } from "./FlowNav";

/** Back / Next at the foot of a step's side panel. */
export function StepFoot({ study }: { study: Study }) {
  const t = useT();
  const he = useApp((s) => s.lang === "he");
  const FLOW = flowSteps(useSweeps(runStepOf));
  const i = FLOW.indexOf(flowStep({ part: "table", table: { step: study.view.step, center: study.view.center }, common: false, systems: 0 }));
  const p = FLOW[i - 1], n = FLOW[i + 1];
  return (
    <div className="sw-step-foot">
      {p && <button className="btn" onClick={() => goFlow(p)}>{he ? "→" : "←"} {flowTitle(t, p)}</button>}
      {n && <button className="btn primary" onClick={() => goFlow(n)}>{flowTitle(t, n)} {he ? "←" : "→"}</button>}
    </div>
  );
}
