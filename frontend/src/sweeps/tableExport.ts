/* A table of a Sweeps study to a file: the table's ⬇ in the navigator (exportTable, a save dialog) and the Export
   dialog (writeTable at a path, TB5). Out of RawStep.tsx so that file exports components only. */
import { pickPath, useApp } from "../store";
import type { TFn } from "../i18n";
import { sweepApi } from "./api";
import { useSweeps, wireQuestion, type Study, type StudyTable } from "./state";
import { NO_ZOOM } from "./zoom";
import { notify, notifyError } from "./notify";

const stem = (n: string) => n.replace(/\.[^.]+$/, "");

/** The roles of a table's columns: the study's for the table in use, the guess for the others. */
export function rolesOf(s: Study, tb: StudyTable) {
  if (tb.id === s.tableId) {
    const removed = new Set(s.question.removed);
    return new Map(s.columns.map((c) => [c.name, removed.has(c.name) ? "ignore" as const : c.role]));
  }
  return new Map(tb.opened.columns.map((c) => [c.name, c.role]));
}

/** A table to a file: the OS-like save dialog at once, CSV / Parquet / Excel or HTML with the parallel
 *  plot (the one chosen first follows the tab on screen); the plot as it was left. The table in use is
 *  written as the study edits it (S2c: removed columns, new columns, the runs kept, fixed values,
 *  names and units) with its recipe in a .recipe.json beside it; another table of the study as read. */
export async function exportTable(t: TFn, study: Study, tb: StudyTable) {
  const st = useSweeps.getState();
  const html = st.dataTab === "plot";
  const p = await pickPath({ mode: "save", title: t("swExportDataHint"), exts: [".csv", ".parquet", ".xlsx", ".html"],
    types: [{ label: "CSV (*.csv)", ext: ".csv" }, { label: "Parquet (*.parquet)", ext: ".parquet" }, { label: "Excel (*.xlsx)", ext: ".xlsx" },
      { label: t("swHtmlWithPlot"), ext: ".html" }], type: html ? 3 : 0,
    defaultName: stem(tb.name) + (html ? ".html" : ".csv") });
  if (!p) return;
  const r = await writeTable(t, study, tb, p);
  if (r) notify(t("swExported", { n: r.rows, path: r.path }));
}

/** A table written at `p` (its format from the extension) - the table's ⬇ and the Export dialog (TB5); null on an error
 *  (said). */
export async function writeTable(t: TFn, study: Study, tb: StudyTable, p: string): Promise<{ path: string; rows: number } | null> {
  const st = useSweeps.getState();
  const ext = (/\.(csv|parquet|xlsx|html)$/i.exec(p)?.[1] ?? "csv").toLowerCase() as "csv" | "parquet" | "xlsx" | "html";
  const v = st.rawViews[tb.id];
  const q = study.question;
  const edited = ext !== "html" && tb.id === study.tableId
    ? { question: { ...wireQuestion(study), removed: q.removed, labels: q.labels, units: q.units },
      recipe: { app: "Signal Viewer", table: tb.name, from: tb.recipe, question: q } }
    : {};
  try {
    const r = await sweepApi.exportTable(tb.id, p, ext, ext !== "html" ? edited : {
      title: tb.name, axes: v?.axes ?? defaultAxes(study, tb), cap: useApp.getState().sweepLines,   // as many rows as the app draws (1.29)
      labels: { "#shown": t("swShown", { n: "{n}", of: "{of}" }), "#clear": t("swRepClear"), "#hint": t("swRepHtmlHint"), "#colour": t("swColourByThis"), "#resetZoom": t("swResetZoom") },
      view: { colorBy: v?.colorBy ?? null, filters: v?.filters ?? {}, zoom: st.zooms[tb.id] ?? NO_ZOOM } });
    st.journal("export", { path: r.path, n: r.rows });
    return r;
  } catch (e) { notifyError(e); return null; }
}

export const defaultAxes = (s: Study, tb: StudyTable) => {
  const role = rolesOf(s, tb);
  return tb.opened.columns.filter((c) => !c.constant && !c.empty && role.get(c.name) !== "id" && role.get(c.name) !== "ignore").map((c) => c.name).slice(0, 12);
};

