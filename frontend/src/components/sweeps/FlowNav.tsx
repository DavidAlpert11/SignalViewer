/* The one stepper of every study - 1 Columns and goal · 2 Run · 3 Data · 4 Results (a ready table: without Run) - a rail at
   the side of the page, as Recordings' tool rail (styles: .rail), above a table and above a study file alike
   (sweeps/flow.ts reads the step from both). Each step says its state in a word (sweeps/railState.ts). It folds to icons,
   and stays so. */
import { useState } from "react";
import { fmtInt, useT, type TFn, type TKey } from "../../i18n";
import { Icon } from "../../icons";
import { getPref, setPref } from "../../prefs";
import { useApp } from "../../store";
import { flowStep, flowSteps, type FlowStep } from "../../sweeps/flow";
import { goFlow, runStepOf } from "../../sweeps/goFlow";
import { heldOf } from "../../sweeps/coverage";
import { onStudy } from "../../sweeps/keptStudies";
import { railWords, type RailFacts } from "../../sweeps/railState";
import { readiness } from "../../sweeps/setup";
import { useSweeps } from "../../sweeps/state";
import { showRunsPage, useRunsPage } from "../../sweeps/runsPage";
import { openRuns, useRunning } from "../../running";
import "./frame.css";

const TITLE: Record<FlowStep, TKey> = { data: "swStepData", columns: "swStepColumns", results: "swStepResults", next: "swCenterNext" };
const ICON: Record<FlowStep, keyof typeof Icon> = { columns: "Table", next: "Send", data: "Data", results: "Star" };
export const flowTitle = (t: TFn, s: FlowStep) => t(TITLE[s]);
export { goFlow };
const FOLDED = "sv3.swRailFolded";

/** The step shown now. */
export function useFlowStep(): FlowStep {
  const part = useSweeps((s) => s.part);
  const step = useSweeps((s) => s.studies[s.active]?.view.step);
  const center = useSweeps((s) => s.studies[s.active]?.view.center);
  const common = useSweeps((s) => s.common.open);
  const systems = useSweeps((s) => s.common.study?.tables.length ?? 0);
  return flowStep({ part, table: step ? { step, center: center ?? "lines" } : null, common, systems });
}

/** What the rail says, from what is on screen: a table beside the study says nothing of the study's rounds. */
function useFacts(): RailFacts {
  const table = useSweeps((s) => s.studies[s.active]);
  const common = useSweeps((s) => s.common);
  const on = useSweeps(onStudy);
  const loop = on ? (common.demo ? common.demoProgress : common.loopProgress) : null;
  const q = table?.question, goal = q?.goals[q.active];
  const planned = on && !common.demo ? common.study : null;
  return {
    running: loop?.running ? loop.round : 0, rounds: loop?.round ?? 0, waits: !!loop?.running && "begin" in loop && !!loop.begin,
    runs: table ? table.answer?.counts.rows ?? table.rows : null,
    meet: table?.answer && !table.evaluating && q!.conditions.length ? heldOf(table) : null,
    goal: table ? !!goal && goal.optimize.length + goal.conditions.length > 0 : null,
    todo: !table && planned ? readiness(planned).missing.length > 0 : null,
  };
}

/** Results asked for by its own button: the answer - not the combination that was opened over it. */
const closeOpen = () => { const st = useSweeps.getState(); if (st.studies[st.active]?.view.pinned !== null && st.studies[st.active]) st.setView({ pinned: null }); };

export default function FlowNav() {
  const t = useT(), lang = useApp((s) => s.lang);
  const cur = useFlowStep();
  const steps = flowSteps(useSweeps(runStepOf));
  const said = railWords(useFacts());
  const runs = useRunsPage((s) => s.on), going = useRunning((s) => s.data?.running.length ?? 0);
  const [folded, setFolded] = useState(() => getPref(FOLDED) === "true");
  const fold = () => { setPref(FOLDED, !folded); setFolded(!folded); };
  const foldSaid = t(folded ? "rlOpen" : "rlFold");
  return (
    <nav className={`rail sw-steps${folded ? " folded" : ""}`} aria-label={t("swSteps")}>
      {steps.map((s, i) => {
        const I = Icon[ICON[s]], word = said[s], state = word ? t(word.key, { n: fmtInt(word.n ?? 0, lang) }) : "";
        const all = `${i + 1} ${flowTitle(t, s)}${state ? ` · ${state}` : ""}`;
        return (
          <button key={s} data-step={s === "data" ? "raw" : s === "columns" ? "roles" : s} data-flow={s}
            className={`sw-step-btn${s === cur && !runs ? " on" : ""}`} aria-current={s === cur && !runs ? "step" : undefined} title={`${all} (Alt+${i + 1})`} aria-label={all} aria-keyshortcuts={`Alt+${i + 1}`}
            onClick={() => { showRunsPage(false); if (s === "results") closeOpen(); goFlow(s); }}>
            <I /><span className="sw-step-head"><span className="sw-step-n">{i + 1}</span><b className="sw-step-name">{flowTitle(t, s)}</b></span>
            {state && <span className="sw-step-state">{state}</span>}
          </button>
        );
      })}
      {/* SWP-1: what runs in the background, apart from the study's steps */}
      <button className={`sw-runs-btn${runs ? " on" : ""}`} aria-current={runs ? "page" : undefined} title={t("rnwOpen")} aria-label={going ? `${t("rnwTitle")} (${going})` : t("rnwTitle")}
        onClick={() => { if (runs) showRunsPage(false); else openRuns(); }}>
        <Icon.Play /><span className="sw-step-head"><b className="sw-step-name">{t("rnwTitle")}</b></span>
        {going > 0 && <span className="sw-runs-n">{fmtInt(going, lang)}</span>}
      </button>
      <span className="spacer" />
      <button className="sw-rail-fold" title={foldSaid} aria-label={foldSaid} aria-pressed={folded} onClick={fold}>
        {folded ? <Icon.Expand /> : <Icon.Collapse />}</button>
    </nav>
  );
}
