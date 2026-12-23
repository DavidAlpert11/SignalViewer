/* The one stepper of every study - 1 Columns and goal · 2 Run · 3 Data · 4 Results (a ready table: without Run) -
   above a table and above a study file alike (sweeps/flow.ts reads the step from both). One slim line, a number and a
   name (rule T): what a step holds now is said on the step itself, and the table's size in the status line. */
import { useT, type TFn, type TKey } from "../../i18n";
import { flowStep, flowSteps, type FlowStep } from "../../sweeps/flow";
import { goFlow, runStepOf } from "../../sweeps/goFlow";
import { useSweeps } from "../../sweeps/state";
import { useLeftHidden, useNarrow } from "../../sweeps/narrow";
import SaveMenu from "./SaveMenu";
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

export default function FlowNav() {
  const t = useT();
  const cur = useFlowStep();
  const study = useSweeps((s) => s.studies[s.active]);
  const narrow = useNarrow();
  const hidden = useLeftHidden();
  // the columns of a table have a side panel to fold (Results and Data have none)
  const panel = !!study && cur === "columns";
  const toggle = () => (narrow ? useSweeps.setState({ narrowOpen: hidden }) : useSweeps.getState().setLeftHidden(!hidden));
  const steps = flowSteps(useSweeps(runStepOf));
  // UX5.3: the area's page head (shell/PanelFrame.tsx's anatomy): its title where a page has its own, then the steps
  return (
    <nav className="sw-steps page-head" aria-label={t("swSteps")}>
      {panel ? <button className="iconbtn sw-panel-toggle" aria-pressed={!hidden} onClick={toggle}
        title={t(hidden ? "swShowPanel" : "swHidePanel")} aria-label={t(hidden ? "swShowPanel" : "swHidePanel")}>{hidden ? "›" : "‹"}</button> : null}
      {steps.map((s, i) => (
        <button key={s} data-step={s === "data" ? "raw" : s === "columns" ? "roles" : s} data-flow={s}
          className={`sw-step-btn${s === cur ? " on" : ""}`} aria-current={s === cur ? "step" : undefined} onClick={() => goFlow(s)}>
          <span className="sw-step-n">{i + 1}</span>{flowTitle(t, s)}</button>
      ))}
      <SaveMenu />
    </nav>
  );
}
