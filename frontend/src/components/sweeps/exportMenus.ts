/* What the Export ▾ menus of Data (what the plot shows, the whole table) and Results (the ranking) hold. */
import type { TFn } from "../../i18n";
import type { MenuItem } from "../../store";
import { say } from "../../sweeps/notify";
import { exportSetRuns, exportSetTable } from "../../sweeps/setsExport";
import type { Study, StudyTable } from "../../sweeps/state";
import { exportTable } from "../../sweeps/tableExport";
import { tableRows } from "../../sweeps/view";
import { openMenu } from "../Overlays";
import { exportPlot } from "./exportPlot";

/** A menu under the button pressed. */
export function openUnder(e: React.MouseEvent, items: MenuItem[]): void {
  const r = (e.currentTarget as HTMLElement).getBoundingClientRect();
  openMenu({ clientX: r.left, clientY: r.bottom + 4, preventDefault() {}, stopPropagation() {} } as React.MouseEvent, items);
}

export const wholeTableItems = (t: TFn, study: Study, tb: StudyTable): MenuItem[] => [
  { label: t("sfExpTable"), run: () => { void exportTable(t, study, tb); } },
  { label: t("sfExpTablePage"), run: () => { void exportTable(t, study, tb, true); } },
];

/** The ranking as its table shows it; the best set's runs first. */
export function rankingItems(t: TFn, study: Study, best: number, lang: string): MenuItem[] {
  const order = tableRows(study, true), n = order.length.toLocaleString(), off = !order.length;
  const each = study.answer!.sets.find((c) => c.name === "#runs" || c.name === "#covered")?.values, ran = each ? order.reduce((k, i) => k + each[i], 0) : order.length * study.answer!.counts.combos;
  return [
    ...(best >= 0 ? [{ label: t("sfExpBestRuns"), run: () => { void exportSetRuns(t, study, [best], "_best_runs"); } }] : []),
    { label: t("swExportSetsN", { n }), disabled: off, run: () => { void exportSetTable(t, study, order); } },
    { label: t("swExportSetRunsN", { n: ran.toLocaleString() }), disabled: off, run: () => { void exportSetRuns(t, study, order); } },
    { label: t("swExportSetsPlotN", { n }), disabled: off, run: () => say(exportPlot(t, study, lang, order)) },
  ];
}
