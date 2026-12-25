/* The chart desktop's panes: which are on screen, a new one, one of another kind (components/sweeps/Desk.tsx draws them). */
import type { DeskPane, PaneKind } from "./model";
import type { Study } from "./state";
import { axisChoices } from "./view";

/** The charts on screen: the study's (every one, `perRow` in a row), or two from its columns. */
export function deskOf(s: Study): { layout: 1 | 2 | 4; panes: DeskPane[]; perRow: 1 | 2 | 4 } {
  const d = s.view.desk;
  const first = firstPanes(s);
  if (!d) return { layout: 2, perRow: 2, panes: first.slice(0, 2) };
  // an older desk: always four panes, `layout` of them on screen
  if (d.perRow === undefined) return { layout: d.layout, perRow: d.layout, panes: first.map((p, i) => d.panes[i] ?? p).slice(0, d.layout) };
  return { layout: d.layout, perRow: d.perRow, panes: s.question.objectives.length > 1 ? d.panes : d.panes.filter((p) => p.kind !== "pareto") };          // (a second goal taken back: no empty card in its place)
}
/** the first charts of a study: points, a histogram, (TB6) contours of the goal over the first two parameters, a box,
 *  a matrix - from its columns; *Add chart* takes the next of them */
function firstPanes(s: Study): DeskPane[] {
  const ch = axisChoices(s);
  const params = s.answer?.sets.filter((c) => c.group === "param").map((c) => c.name).filter((c) => ch.includes(c)) ?? [];
  const goal = ch.includes("#goal") ? "#goal" : s.answer?.sets.find((c) => c.group === "output")?.name ?? ch[0] ?? "";
  const first: DeskPane[] = [
    { kind: "scatter", x: params[0] ?? ch[0] ?? "", y: goal },
    { kind: "histogram", x: goal },
    ...(params.length >= 2 && goal ? [{ kind: "contour" as const, x: params[0], y: params[1], z: goal }] : []),
    { kind: "box", x: goal },
    { kind: "matrix", columns: [...params.slice(0, 4), goal].filter(Boolean), corr: "pearson" },
  ];
  return first;
}
/** a new chart: the next of the first ones not on screen, or points */
export function newPane(s: Study, have: DeskPane[]): DeskPane {
  const firsts = firstPanes(s);
  return firsts.find((p) => !have.some((h) => h.kind === p.kind)) ?? { ...firsts[0] };
}

/** A chart's columns when it becomes kind `k` (a new chart of that kind, or a pane's kind changed): what it had where
 *  it fits, else that kind's own defaults. */
export function kindDefaults(study: Study, pane: Partial<DeskPane>, k: PaneKind): Partial<DeskPane> {
  const choices = axisChoices(study);
  const p: Partial<DeskPane> = { kind: k };
  if ((k === "scatter" || k === "bubble") && !pane.y) p.y = choices[1] ?? choices[0];
  if (k === "bubble" && !pane.size) p.size = choices[2] ?? choices[0];
  if (k === "contour") {           // TB4: two parameters on the axes, the goal (or a result) as the colour - not another chart's axes
    const ps = study.answer?.sets.filter((c) => c.group === "param").map((c) => c.name).filter((c) => choices.includes(c)) ?? [];
    p.x = ps[0] ?? choices[0];
    p.y = ps[1] ?? choices.find((c) => c !== p.x) ?? choices[0];
    p.z = choices.find((c) => c === "#goal") ?? choices.find((c) => c !== p.x && c !== p.y && !ps.includes(c)) ?? choices.find((c) => c !== p.x && c !== p.y) ?? choices[0];
  }
  if ((k === "matrix" || k === "pca" || k === "som") && !pane.columns?.length) p.columns = choices.slice(0, 4);
  if (k === "map") { const ps = study.answer?.sets.filter((c) => c.group === "param").map((c) => c.name) ?? []; p.x = ps[0]; p.y = ps[1]; }
  if ((k === "histogram" || k === "box" || k === "history") && !pane.x) p.x = choices.includes("#goal") ? "#goal" : choices[0];
  return p;
}
