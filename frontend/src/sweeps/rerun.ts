/* The combinations (sets) ticked to run again: written out as a run list, or run from the app. */
import { pickPath, type MenuItem } from "../store";
import type { TFn } from "../i18n";
import { sweepApi } from "./api";
import { askClean } from "./askClean";
import { goFlow, runMore } from "./goFlow";
import { runsFromApp } from "./missing";
import { notify, notifyError, say } from "./notify";
import { useSweeps, wireQuestion, type Study } from "./state";
import { isUnsaved, loopAction, useStudyPanel } from "./studyStore";

async function exportTicked(t: TFn, onlyMissing: boolean): Promise<void> {
  const st = useSweeps.getState();
  st.setView({ onlyMissing });
  const p = await pickPath({ mode: "save", title: t("swExportRerun"), exts: [".csv"], defaultName: "rerun.csv" });
  if (!p) return;
  say(st.exportRerun(p).then((r) => { st.journal("export", { path: r.path, n: r.rows }); return t("swExported", { n: r.rows, path: r.path }); }));
}
export const rerunItems = (t: TFn): MenuItem[] => [
  { label: t("swRerunAll"), run: () => { void exportTicked(t, false); } },
  { label: t("swOnlyMissing"), run: () => { void exportTicked(t, true); } },
];

/** *Run them*: a study run from the app sends them as its next round (their exact values are the server's: the page has
 *  them as 32-bit numbers); a ready table gets its Run step, where the list waits. */
export async function runTicked(t: TFn, study: Study, saveFirst: () => Promise<boolean>): Promise<void> {
  if (!runsFromApp()) { runMore(); return; }
  if (isUnsaved() || !useStudyPanel.getState().path) { if (!(await saveFirst())) return; }
  try {
    const clean = await askClean(t, true);
    if (clean === null) return;
    const sets = await Promise.all(study.view.rerun.map((i) => sweepApi.set(study.tableId, wireQuestion(study), i).then((d) => d.params)));
    await loopAction("next", clean ?? undefined, { manual: { sets } });
    if (useStudyPanel.getState().error) return;
    notify(t("swNextSent", { n: sets.length }));
    goFlow("next");
  } catch (e) { notifyError(e); }
}
