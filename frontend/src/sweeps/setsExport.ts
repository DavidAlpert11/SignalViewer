/* The combinations (sets) written to a file, for Data's and Results' Export: a row each with the table's columns, or
   every run of theirs with the table's own columns. */
import { pickPath } from "../store";
import type { TFn } from "../i18n";
import { sweepApi } from "./api";
import { columnsOf } from "./heldSets";
import { notify, notifyError } from "./notify";
import type { RunSelection } from "./selection";
import { useSweeps, wireQuestion, type Study } from "./state";
import { colLabel, tableColumns, TABLE_FIXED } from "./view";

const RUN_FILES = [".csv", ".xlsx", ".parquet"];
const RUN_TYPES = [{ label: "CSV (*.csv)", ext: ".csv" }, { label: "Excel (*.xlsx)", ext: ".xlsx" }, { label: "Parquet (*.parquet)", ext: ".parquet" }];
const base = (s: Study): string => s.name.replace(/\.[^.]+$/, "");
const wrote = (path: string, n: number): void => useSweeps.getState().journal("export", { path, n });

/** The sets in this order, a row each, the columns shown (CSV or Excel, by the ending). */
export async function exportSetTable(t: TFn, study: Study, order: number[]): Promise<void> {
  const p = await pickPath({ mode: "save", title: t("swExportSets"), exts: [".csv", ".xlsx"], types: RUN_TYPES.slice(0, 2), defaultName: `${base(study)}_sets.csv` });
  if (!p) return;
  const names = [...TABLE_FIXED, ...tableColumns(study), ...(study.view.tableColumns?.includes("#beside") ? ["#beside"] : [])];
  try {
    const r = await sweepApi.exportSets(study.tableId, wireQuestion(study), order, columnsOf(study.answer, order), names, Object.fromEntries(names.map((c) => [c, colLabel(t, study, c)])), p);
    notify(t("swExportedSets", { n: r.rows, path: r.path }));
    wrote(r.path, r.rows);
  } catch (e) { notifyError(e); }
}

/** Every run of these sets, or of what is selected on the whole table - every column of the table. */
export async function exportRuns(t: TFn, study: Study, of: { sets: number[] } | { select: RunSelection }, end: string, title: string): Promise<void> {
  const p = await pickPath({ mode: "save", title, exts: RUN_FILES, types: RUN_TYPES, defaultName: `${base(study)}${end}.csv` });
  if (!p) return;
  try {
    const r = await sweepApi.exportRows(study.tableId, wireQuestion(study), { ...of, values: columnsOf(study.answer, ("sets" in of ? of.sets : of.select.sets) ?? []) }, p);
    notify(t("swExported", { n: r.rows, path: r.path }));
    wrote(r.path, r.rows);
  } catch (e) { notifyError(e); }
}
export const exportSetRuns = (t: TFn, study: Study, sets: number[], end = "_runs"): Promise<void> => exportRuns(t, study, { sets }, end, t("swExportSetRuns"));
