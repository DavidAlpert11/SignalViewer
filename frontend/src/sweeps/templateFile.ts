/* A table's template as a file of its own, to share: saved (and kept in the templates), and one from a file put to the table. *Save* has both. */
import type { TFn } from "../i18n";
import { pickPath } from "../store";
import { sweepApi } from "./api";
import { notify, notifyError } from "./notify";
import { useSweeps, type Study } from "./state";
import { templateSummary } from "./templates";

/** Save: the template as a JSON file to share (and kept in the templates); Load: one from a file. */
export async function saveTemplateFile(t: TFn, study: Study) {
  const p = await pickPath({ mode: "save", title: t("swSaveTemplate"), exts: [".json"], defaultName: study.name.replace(/\.[^.]+$/, "") + "_template.json" });
  if (!p) return;
  const name = (p.split(/[\\/]/).pop() ?? "template").replace(/\.json$/i, "");
  try {
    await useSweeps.getState().saveTemplate(name);
    const r = await sweepApi.exportTemplate(name, p);
    notify(t("swSaved", { path: r.path }));
  } catch (e) { notifyError(e); }
}
export async function loadTemplateFile(t: TFn) {
  const p = await pickPath({ mode: "open", title: t("swLoadTemplate"), exts: [".json"] });
  if (!p) return;
  try {
    const st = useSweeps.getState();
    const name = await st.importTemplate(p);
    const r = st.applyTemplate(name);
    if (r) notify(templateSummary(t, r), r.skippedFormulas.length || r.newColumns.length ? "info" : "info", 12000);
  } catch (e) { notifyError(e); }
}
