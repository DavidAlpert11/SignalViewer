import { deskOf } from "../components/sweeps/Desk";
import { useSweeps, type Study } from "./state";

/** The Results' charts with a Pareto chart (added when there is none): the objectives' trade-off. */
export function showPareto(study: Study) {
  const st = useSweeps.getState();
  const desk = deskOf(study);
  const has = desk.panes.findIndex((p) => p.kind === "pareto");
  const panes = has >= 0 ? desk.panes : [{ kind: "pareto" as const }, ...desk.panes];
  st.setView({ step: "results", center: "charts", desk: { ...desk, panes } });
}
