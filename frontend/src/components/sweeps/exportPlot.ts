/* The parallel plot alone, as one interactive page (HTML) - the plot toolbar's *Export plot* and the sets table's
   menu. (TR7: it was the Sweeps Report tab's file; the report itself is the top row's Report, the journal is in
   Results' side panel - JournalFold.) */
import { pickPath } from "../../store";
import type { useT } from "../../i18n";
import { sweepApi } from "../../sweeps/api";
import { useSweeps, wireQuestion, type Study } from "../../sweeps/state";
import { pageWords } from "../../sweeps/pageWords";
import { viewOf } from "../../sweeps/tableExport";
import { colLabel, setColumns, shownAxes } from "../../sweeps/view";

/** The parallel plot alone, interactive (HTML): of every set, or `only` those (the table's, S14); `ranges`: with the ranges dragged on the plot. */
export async function exportPlot(t: ReturnType<typeof useT>, study: Study, lang: string, only?: number[], ranges = false): Promise<string> {
  const p = await pickPath({ mode: "save", title: t("swExportPlot"), exts: [".html"], defaultName: study.name.replace(/\.[^.]+$/, "") + (only && !ranges ? "_sets_plot.html" : "_plot.html") });
  if (!p) return "";
  const cols = setColumns(study);
  const labels: Record<string, string> = Object.fromEntries([...cols.keys()].map((n) => [n, colLabel(t, study, n)]));
  Object.assign(labels, pageWords(t));
  const r = await sweepApi.report(study.tableId, wireQuestion(study), { format: "plot", path: p, title: study.name, lang, labels, axes: shownAxes(study),
    view: only && !ranges ? { ...viewOf(study), filters: {} } : viewOf(study), ...(only ? { only } : {}) });
  useSweeps.getState().journal("export", { path: r.path });
  return t("swSaved", { path: r.path });
}
