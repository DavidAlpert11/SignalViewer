/* The flow's steps (flow.ts) acted on: where the area stands now, and a click on a step - apart from flow.ts so
   that stays pure (its unit test needs no store). */
import { flowGo, flowStep, flowSteps, hasRun, type FlowAt, type FlowStep } from "./flow";
import { onStudy } from "./keptStudies";
import { useSweeps, type Part, type SweepsState } from "./state";
import { runsHere } from "./tableRoles";

/** Where the area stands now (the store read once - for clicks, not for rendering). */
function flowAt(): FlowAt {
  const st = useSweeps.getState(), s = st.studies[st.active];
  return { part: st.part, table: s ? { step: s.view.step, center: s.view.center } : null, common: st.common.open, systems: st.common.study?.tables.length ?? 0 };
}

/** Whether what is on screen has a Run step (flow.ts hasRun), from the store: a table beside the study in hand has none of
 *  the study's (J1). */
export function runStepOf(st: Pick<SweepsState, "studies" | "active" | "common" | "part">): boolean {
  const c = st.common, s = st.studies[st.active], on = onStudy(st);
  return hasRun({ recordings: !!s?.recordings && !on, study: on, ready: !!c.guess && !!c.study && !runsHere(c.study), part: st.part, view: s?.view ?? null });
}
/** The steps there are now, in order, and the one shown - for clicks and keys. */
export const stepsNow = (): FlowStep[] => flowSteps(runStepOf(useSweeps.getState()));
export const stepNow = (): FlowStep => flowStep(flowAt());

/** *Run more from the app...*: a ready table gets its Run step, and opens on it. */
export function runMore(): void {
  if (useSweeps.getState().studies.length) useSweeps.getState().setView({ runStep: true });
  goFlow("next");
}

/** The steps the user asked for, counted: work that opens a table in the background (a round's first results) and
 *  then puts the screen back can see the user moved meanwhile, and keep where that click took it (a click is never undone). */
const asked = { n: 0, to: null as FlowStep | null, part: null as Part | null };
export const flowAsked = (): { n: number; to: FlowStep | null; part: Part | null } => ({ ...asked });
/** *New study…* is such a place too: it was left for the results of a round that came in while it opened. */
export function askedNew(): void { asked.n += 1; asked.to = null; asked.part = "new"; }

/** Go to a step (a no-op when it has nothing to show yet). */
export function goFlow(to: FlowStep): void {
  asked.n += 1;
  asked.to = to;
  const go = flowGo(flowAt(), to);
  asked.part = go ? go.part : null;
  if (!go) return;
  if (go.view && Object.keys(go.view).length) useSweeps.getState().setView(go.view);
  useSweeps.setState({ part: go.part });
}

/** For after a wait (a table is read, and its opening moves the page): there, or to the step the person chose since this was asked - a click is never undone. */
export function goFlowAfter(to: FlowStep): () => void {
  const was = asked.n;
  return () => goFlow(asked.n !== was && asked.to ? asked.to : to);
}
