/* What the server is asked of the best (/api/sweep/best and its exports), and the command of the one asked for, copied - for
   *Export ▾* and *Copy the command* beside the summary. */
import type { TFn } from "../i18n";
import { fileOf } from "./conclusion";
import { notify } from "./notify";
import { wireQuestion, type Study } from "./state";
import { stripApi, type Which } from "./stripApi";
import { iso } from "./stripText";
import { useStudyPanel } from "./studyStore";

/** how many of the best a "best ten" holds */
export const BEST_TOP = 10;
export const askOf = (study: Study, which: Which, per_run = false, each = false) => {
  const c = useStudyPanel.getState();
  return { id: study.tableId, question: wireQuestion(study), which, n: BEST_TOP, ...(per_run ? { per_run } : {}), ...(each ? { each } : {}), ...(fileOf(study) && c.study ? { study: c.study, study_path: c.path } : {}) };
};
/** ✓'s command once one is chosen, else ★'s - the menu says whose. */
export async function copyCommand(t: TFn, study: Study, set?: Record<string, unknown>): Promise<void> {
  const r = await stripApi.best({ ...askOf(study, "best"), ...(set ? { set } : {}) }), at = r.columns.findIndex((c) => c.group === "command"), cmd = at < 0 ? "" : String(r.rows[0]?.[at] ?? "");
  if (!cmd) { notify(r.problem || t("tpExNoCommand"), "error"); return; }
  await navigator.clipboard.writeText(cmd);
  notify(t("tpExCopied", { cmd: iso(cmd) }), "info", 9000);
}

