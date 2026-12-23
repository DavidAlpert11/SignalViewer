/* The one stepper of every study - 1 Columns and goal · 2 Run · 3 Data · 4 Results (a ready table: without Run) -
   above a table and above a study file alike (sweeps/flow.ts reads the step from both). Each step says where it
   stands, and each can be pressed: one with nothing to show yet says what comes first. It replaced the table's
   four steps (StepNav) and the study file's navigator items (Set up, Together) and its Run column. */
import { fmtInt, useT, type TFn, type TKey } from "../../i18n";
import { useApp } from "../../store";
import { flowStep, flowSteps, type FlowStep } from "../../sweeps/flow";
import { goFlow, runStepOf } from "../../sweeps/goFlow";
import { isRecordings, useSweeps, type Study } from "../../sweeps/state";
import { hasGoal, params, readiness, setupDone } from "../../sweeps/setup";
import { heldOf } from "../../sweeps/coverage";
import { rerunCount } from "../../sweeps/split";
import { useLeftHidden, useNarrow } from "../../sweeps/narrow";
import type { StudyPanelState } from "../../sweeps/studyStore";
import SaveMenu from "./SaveMenu";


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

/** A step that works on a table, none open: a study that has tables names them; else one is needed. */
const noTable = (t: TFn, cs: StudyPanelState["study"] | null): string =>
  cs?.tables.length ? t("flOpenOne", { n: cs.tables.length }) : t("flNeedsTable");

/** One line under each step's name: what it holds now. */
function status(t: TFn, lang: "en" | "he", s: Study | undefined, c: StudyPanelState, step: FlowStep, rec: boolean): string {
  const cs = c.open ? c.study : null;
  // the demo has its own progress (the lecturer's review 3.11: "no runs yet" after 1,728 runs)
  const rounds = c.loopProgress?.round || c.demoProgress?.round || cs?.history?.length || 0;
  // a study made of tables that are there (the three drones) has their runs, and no round of its own
  const there = c.result && !rounds ? c.result.tables.reduce((a, x) => a + x.rows, 0) : 0;
  switch (step) {
    case "data":
      if (s) return t(rec ? "swStRawRec" : "swStRaw", { rows: s.rows.toLocaleString(), cols: s.columns.length });
      return cs ? (rounds ? t("flAfterRound", { k: fmtInt(rounds, lang) }) : there ? t("flRunsReady", { n: fmtInt(there, lang), t: c.result!.tables.length }) : t("flNoRunsShort")) : "";
    // EV0b: a study with no table open is defined here - its envelope's size once it has one
    // SM-E17: with what is asked of the columns - the goal is set there
    case "columns": {
      const limits = (n: number) => t(n === 1 ? "swStLimit1" : "swStLimits", { c: fmtInt(n, lang) });
      if (s) {
        const n = s.question.conditions.length, o = s.question.goals[s.question.active]?.optimize.length ?? 0;
        // a folder of recordings has measures, not scenarios and parameters (the lecturer's review 3.10)
        if (rec) return `${t(s.summary.outputs.length === 1 ? "swStMeasure1" : "swStMeasureCount", { o: s.summary.outputs.length })} · ${n ? limits(n) : t("swStNoLimits")}`;
        return `${t("swStRoles", { p: s.summary.params.length, h: s.summary.holds.length, o: s.summary.outputs.length })} · ${n || o ? [n ? limits(n) : "", o ? t("swStOptimize", { o }) : ""].filter(Boolean).join(" · ") : t("flNoGoalYet")}`;
      }
      if (!cs) return noTable(t, cs);
      const r = readiness(cs);
      const space = params(cs).length && !r.missing.includes("range") ? (r.full && r.fullRuns === null ? t("flSets", { n: fmtInt(r.full.reduce((a, b) => a * b, 1), lang) }) : t("flEnvelope", { n: fmtInt(r.fullRuns ?? r.runs, lang) })) : t("flDefined", { n: setupDone(cs, !!c.guess).filter(Boolean).length });
      return `${space} · ${t(hasGoal(cs) ? "flGoalSet" : "flNoGoalYet")}`;
    }
    case "results":
      if (s && rec) return t(s.question.conditions.length && s.answer ? "rcStResults" : "swStRecordings", { n: heldOf(s), of: s.answer?.counts.sets ?? s.rows });
      if (s) return !s.answer ? (s.evalError ? t("swStNeedParam") : "…") : s.question.conditions.length ? t("swStResults", { n: heldOf(s), of: s.answer.counts.sets })
        : t("swStNoGoal", { of: s.answer.counts.sets });
      return cs && cs.tables.length > 1 ? t("flSystems", { n: cs.tables.length }) : cs ? (rounds ? t("flAfterRound", { k: fmtInt(rounds, lang) }) : t("flNoRunsShort")) : t("flNeedsTable");
    case "next": {
      const k = c.loopProgress?.round ?? c.demoProgress?.round ?? cs?.history?.length ?? 0;
      if (cs && !c.demo && readiness(cs).missing.length && !k) return t("flNotReady");
      if (cs && !c.demo && k && !hasGoal(cs)) return t("flNeedsGoal");          // SF1: the loop asks for it here
      const n = s ? rerunCount(s) : 0;
      return [k ? t("flRounds", { k: fmtInt(k, lang) }) : "", n ? t("flRerun", { n }) : ""].filter(Boolean).join(" · ") || t("flPropose");
    }
  }
}

export default function FlowNav() {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const cur = useFlowStep();
  const study = useSweeps((s) => s.studies[s.active]);
  const common = useSweeps((s) => s.common);
  const narrow = useNarrow();
  const hidden = useLeftHidden();
  // the steps of a table have a side panel to fold (Data's tables list and Next runs' settings are their own)
  const panel = !!study && (cur === "columns" || (cur === "results" && useSweeps.getState().part !== "together"));
  const toggle = () => (narrow ? useSweeps.setState({ narrowOpen: hidden }) : useSweeps.getState().setLeftHidden(!hidden));
  const rec = useSweeps(isRecordings);
  const steps = flowSteps(useSweeps(runStepOf));
  const ci = steps.indexOf(cur);
  // UX5.3: the area's page head (shell/PanelFrame.tsx's anatomy): its title where a page has its own, then the steps
  return (
    <nav className="sw-steps page-head" aria-label={t("swSteps")}>
      {panel ? <button className="iconbtn sw-panel-toggle" aria-pressed={!hidden} onClick={toggle}
        title={t(hidden ? "swShowPanel" : "swHidePanel")} aria-label={t(hidden ? "swShowPanel" : "swHidePanel")}>{hidden ? "›" : "‹"}</button>
        // SM-E20: its place is kept on a table's steps that have no panel (Data, Next runs) - the steps never shift
        : !!study && <span className="iconbtn sw-panel-slot" aria-hidden="true" />}
      {steps.map((s, i) => {
        return (
          <button key={s} data-step={s === "data" ? "raw" : s === "columns" ? "roles" : s} data-flow={s}
            className={`sw-step-btn${s === cur ? " on" : ""}${ci > i ? " done" : ""}`} aria-current={s === cur ? "step" : undefined} onClick={() => goFlow(s)}>
            <span className="sw-step-n">{i + 1}</span>
            <span className="sw-step-txt"><b>{flowTitle(t, s)}</b><span>{status(t, lang, study, common, s, rec)}</span></span>
          </button>
        );
      })}
      <SaveMenu />
    </nav>
  );
}
