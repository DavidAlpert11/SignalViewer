import { deskOf, kindDefaults } from "../components/sweeps/Desk";
import type { DeskPane, PaneKind } from "./model";
import { useSweeps, type Study } from "./state";

/** The Results' charts with one of a kind, first (added when there is none). */
export function showChart(study: Study, kind: PaneKind) {
  const st = useSweeps.getState();
  const desk = deskOf(study);
  const has = desk.panes.some((p) => p.kind === kind);
  const panes = has ? desk.panes : [(kind === "pareto" ? { kind } : kindDefaults(study, {}, kind)) as DeskPane, ...desk.panes];
  st.setView({ step: "results", center: "charts", desk: { ...desk, panes } });
}
/** The objectives' trade-off. */
export const showPareto = (study: Study): void => showChart(study, "pareto");
