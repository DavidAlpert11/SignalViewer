/* The one stepper of every study - 1 Columns and goal · 2 Run · 3 Data · 4 Results (a ready table: without Run) -
   above a table and above a study file alike (sweeps/flow.ts reads the step from both). One slim line, a number and a
   name (rule T): what a step holds now is said on the step itself, and the table's size in the status line. */
import { useT, type TFn, type TKey } from "../../i18n";
import { flowStep, flowSteps, type FlowStep } from "../../sweeps/flow";
import { goFlow, runStepOf } from "../../sweeps/goFlow";
import { useSweeps } from "../../sweeps/state";
import SaveMenu from "./SaveMenu";
import BackToStudy from "./BackToStudy";
import "./frame.css";

const TITLE: Record<FlowStep, TKey> = { data: "swStepData", columns: "swStepColumns", results: "swStepResults", next: "swCenterNext" };
export const flowTitle = (t: TFn, s: FlowStep) => t(TITLE[s]);
export { goFlow };

/** The step shown now. */
export function useFlowStep(): FlowStep {
  const part = useSweeps((s) => s.part);
  const step = useSweeps((s) => s.studies[s.active]?.view.step);
  const center = useSweeps((s) => s.studies[s.active]?.view.center);
  const common = useSweeps((s) => s.common.open);
  const systems = useSweeps((s) => s.common.study?.tables.length ?? 0);
  return flowStep({ part, table: step ? { step, center: center ?? "lines" } : null, common, systems });
}

/** Results asked for by its own button: the answer - not the combination that was opened over it. */
const closeOpen = () => { const st = useSweeps.getState(); if (st.studies[st.active]?.view.pinned !== null && st.studies[st.active]) st.setView({ pinned: null }); };

export default function FlowNav() {
  const t = useT();
  const cur = useFlowStep();
  const steps = flowSteps(useSweeps(runStepOf));
  // UX5.3: the area's page head (shell/PanelFrame.tsx's anatomy): its title where a page has its own, then the steps
  return (
    <nav className="sw-steps page-head" aria-label={t("swSteps")}>
      {steps.map((s, i) => (
        <button key={s} data-step={s === "data" ? "raw" : s === "columns" ? "roles" : s} data-flow={s}
          className={`sw-step-btn${s === cur ? " on" : ""}`} aria-current={s === cur ? "step" : undefined} title={`${flowTitle(t, s)} (Alt+${i + 1})`} aria-keyshortcuts={`Alt+${i + 1}`} onClick={() => { if (s === "results") closeOpen(); goFlow(s); }}>
          <span className="sw-step-n">{i + 1}</span><b className="sw-step-name" data-name={flowTitle(t, s)}>{flowTitle(t, s)}</b></button>
      ))}
      <BackToStudy />
      <SaveMenu />
    </nav>
  );
}
