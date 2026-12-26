/* SC (owner, 2026-12-17): run the missing scenarios - one action for the sets that ran some scenarios and not others
   (all of them, from Results' count; or one, from its detail). A study run from the app sends them as one round (the
   server finds exactly the missing runs, svcore/scenarios.missing_runs); a table alone (or a study that does not run
   from the app) writes them as a run list - the sets x only the combinations they miss. */
import { pickPath } from "../store";
import type { TFn } from "../i18n";
import { sweepApi } from "./api";
import { useSweeps, wireQuestion, type Study } from "./state";
import { askClean } from "./askClean";
import { onStudy } from "./keptStudies";
import { isUnsaved, loopAction, useStudyPanel } from "./studyStore";
import { columnsOf } from "./heldSets";
import { notify, notifyError } from "./notify";

/** The sets (indices) that miss a scenario combination of the table. */
export function incompleteSets(study: Study): number[] {
  // (judged where it was measured, a combination is "complete" on screen: here what counts is the scenarios it did not run)
  const where = !!study.answer?.counts.where, all = where ? study.answer!.counts.combos : 1;
  const c = study.answer?.sets.find((x) => x.name === (where ? "#covered" : "#complete"));
  if (!c) return [];
  const out: number[] = [];
  c.values.forEach((v, i) => { if (v < all) out.push(i); });
  return out;
}

/** How many sets miss a scenario nobody sent (an answer of before did not tell them from the failed ones). */
export const lacking = (c: { sets: number; complete: number; missing?: number }): number => c.missing ?? c.sets - c.complete;

/** Whether the missing runs go to the study's loop (it runs from the app, and is what is on screen) or into a run list. */
export const runsFromApp = (): boolean => {
  const p = useStudyPanel.getState();
  return onStudy(useSweeps.getState()) && !p.demo && !!p.study?.launcher?.submit?.length;
};

/** What its button says it does: runs them - or, of a table with no program, writes the list of them. */
export const missingWords = (t: TFn): string => t(runsFromApp() ? "scRunMissing" : "scListMissing");

/** failed: the runs that crashed, again (a study's only) - else the scenarios never sent.
 *  one: a single set - its index and its exact parameter values (the set's detail has them from the server); none:
 *  every set that misses a combination. */
export async function runMissing(study: Study, t: TFn, saveFirst: () => Promise<boolean>,
  one: { index: number; params: Record<string, number | string | null> } | null = null, failed = false): Promise<void> {
  const which = one ? [one.index] : incompleteSets(study);
  if (!which.length) return;
  const n = one ? 1 : (failed ? study.answer?.counts.failed : study.answer?.counts.missing) ?? which.length;
  if (runsFromApp()) {
    if (isUnsaved() || !useStudyPanel.getState().path) { if (!(await saveFirst())) return; }
    let clean: boolean | null | undefined;
    try { clean = await askClean(t, true); } catch (e) { notifyError(e); return; }
    if (clean === null) return;
    try {
      await loopAction("next", clean ?? undefined, { manual: failed ? { failed: one ? [one.params] : true } : { missing: one ? [one.params] : true } });
      if (!useStudyPanel.getState().error) notify(t(failed ? "swRunAgainSent" : "scMissingSent", { n }));
    } catch (e) { notifyError(e); }
    return;
  }
  const p = await pickPath({ mode: "save", title: t("scListMissing"), exts: [".csv"], defaultName: "missing_scenarios.csv" });
  if (!p) return;
  try {
    const r = await sweepApi.exportRerun(study.tableId, wireQuestion(study), which, columnsOf(study.answer, which), true, p, []);
    useSweeps.getState().journal("export", { path: r.path, n: r.rows });
    notify(t("swExported", { n: r.rows, path: r.path }));
  } catch (e) { notifyError(e); }
}

/** MC (C7): *More samples for the leaders* - one round of the next seeds for the leading sets only (the server picks
 *  them: svcore/loop.more_samples_round), sent like the missing scenarios: the study saved first, its folder asked. */
export async function moreSamples(t: TFn, saveFirst: () => Promise<boolean>): Promise<void> {
  if (isUnsaved() || !useStudyPanel.getState().path) { if (!(await saveFirst())) return; }
  let clean: boolean | null | undefined;
  try { clean = await askClean(t, true); } catch (e) { notifyError(e); return; }
  if (clean === null) return;
  try {
    await loopAction("next", clean ?? undefined, { manual: { samples: true } });
    const err = useStudyPanel.getState().error;
    if (err) notify(err, "error"); else notify(t("mcMoreSent"));
  } catch (e) { notifyError(e); }
}
