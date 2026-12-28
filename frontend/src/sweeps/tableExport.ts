/* A table of a Sweeps study to a file: the table's ⬇ in the navigator (exportTable, a save dialog) and the Export
   dialog (writeTable at a path, TB5). Out of RawStep.tsx so that file exports components only. */
import { pickPath, useApp } from "../store";
import type { TFn } from "../i18n";
import { sweepApi } from "./api";
import { useSweeps, wireQuestion, type Study, type StudyTable } from "./state";
import { hasFilter } from "./filters";
import { filterParts } from "./tabs";
import { modeColumns, scaleOf, shownAxes } from "./view";
import { wireFilters } from "./selection";
import { pageWords } from "./pageWords";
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

/** The study's lines as they are on screen, for a page: their colour, the ranges dragged on them (a text column's by its
 *  labels), each axis's scale and direction. */
export function viewOf(study: Study) {
  const v = study.view, { cols } = modeColumns(study);
  const p = study.answer ? filterParts(study) : null;
  const on = p ? { ...p.both, ...(v.mode === "runs" ? p.runs : p.sets) } : v.filters;
  return { colorBy: v.colorBy, filters: wireFilters(cols, Object.fromEntries(Object.entries(on).filter(([, f]) => hasFilter(f)))),
    scales: Object.fromEntries(shownAxes(study).map((a) => [a, scaleOf(study, a, cols.get(a))])), reversed: v.reversed };
}

/** A table's parallel plot as it is on screen, for its page (HTML): the table's own columns, their colour, the ranges
 *  dragged on them, their scales and directions, the zoom. */
function plotOf(study: Study, tb: StudyTable) {
  const st = useSweeps.getState(), raw = st.rawViews[tb.id];
  const rawView = { colorBy: raw?.colorBy ?? null, filters: {}, scales: raw?.scales ?? {}, reversed: raw?.reversed ?? {} };
  if (tb.id !== study.tableId) return { axes: raw?.axes ?? defaultAxes(study, tb), view: { ...rawView, zoom: st.zooms[tb.id] ?? NO_ZOOM } };
  const own = new Set(tb.opened.columns.map((c) => c.name));
  const p = study.answer ? filterParts(study) : null;
  // the page holds the table's runs: the runs' own ranges with those of the inputs, whichever lines are on screen
  const filters = p ? wireFilters(new Map([...modeColumns(study).cols].filter(([c]) => own.has(c))), Object.fromEntries(Object.entries({ ...p.both, ...p.runs }).filter(([c, f]) => own.has(c) && hasFilter(f)))) : {};
  const shown = study.answer ? shownAxes(study).filter((a) => own.has(a)) : raw?.axes ?? [];
  const on = study.answer ? viewOf(study) : rawView;
  return { axes: shown.length > 1 ? shown : defaultAxes(study, tb), view: { ...on, colorBy: on.colorBy && own.has(on.colorBy) ? on.colorBy : null, filters,
    zoom: st.zooms[study.answer ? resZoom(study) : tb.id] ?? NO_ZOOM } };
}

/** A table to a file: the OS-like save dialog at once, CSV / Parquet / Excel, or HTML with the parallel plot as it is
 *  on screen (`html`: that one first). The table in use is written as the study edits it (S2c: removed columns, new
 *  columns, the runs kept, fixed values, names and units) with its recipe in a .recipe.json beside it; another table
 *  of the study as read. */
export async function exportTable(t: TFn, study: Study, tb: StudyTable, html = false) {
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
  const q = study.question;
  const edited = ext !== "html" && tb.id === study.tableId
    ? { question: { ...wireQuestion(study), removed: q.removed, labels: q.labels, units: q.units },
      recipe: { app: "Signal Viewer", table: tb.name, from: tb.recipe, question: q } }
    : {};
  try {
    const plot = ext === "html" ? plotOf(study, tb) : null;
    const r = await sweepApi.exportTable(tb.id, p, ext, !plot ? edited : {
      title: tb.name, axes: plot.axes, cap: useApp.getState().sweepLines,   // as many rows as the app draws (1.29)
      labels: pageWords(t), lang: useApp.getState().lang,
      view: plot.view });
    st.journal("export", { path: r.path, n: r.rows });
    return r;
  } catch (e) { notifyError(e); return null; }
}

/** The key of the zoom of a study's plot in Data. */
export const resZoom = (s: Study): string => `res:${s.tableId}`;

export const defaultAxes = (s: Study, tb: StudyTable) => {
  const role = rolesOf(s, tb);
  return tb.opened.columns.filter((c) => !c.constant && !c.empty && role.get(c.name) !== "id" && role.get(c.name) !== "ignore").map((c) => c.name).slice(0, 12);
};

