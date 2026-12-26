/* B2: the round's results read again - *Merge now* while it runs (a snapshot, in *More*), *Merge again* once it ended. */
import { marked } from "../i18n/drawn";
import type { TFn } from "../i18n";
import { notify, notifyError } from "./notify";
import { studyApi } from "./studyApi";
import { setResults } from "./setup";
import { editStudy, followWholeTables, refreshLoop, saveStudyAs, useStudyPanel } from "./studyStore";
import type { RoundReport } from "./studyTypes";

/** ... of which some were read before and their files have moved aside since: where they are. */
export const keptSaid = (t: TFn, r: RoundReport): string => (!r.kept ? "" : ` ${r.kept.where ? t("tpDtKept", { n: r.kept.n, where: marked`\u2066${r.kept.where}\u2069` }) : t("tpDtKeptGone", { n: r.kept.n })}`);

export async function mergeRound(t: TFn): Promise<void> {
  const { path } = useStudyPanel.getState();
  try {
    const r = await studyApi.merge(path);
    notify(t(r.partial ? "nrMergedNow" : "nrMerged", { back: r.back, sent: r.sent }) + keptSaid(t, r));
    await studyApi.status(path, true);
  } catch (e) { notifyError(e); }
}

/** The results are read where the program wrote them, from now on - and round k's at once. */
export async function readThere(t: TFn, dir: string, k: number): Promise<void> {
  const { path } = useStudyPanel.getState();
  editStudy((s) => setResults(s, { dir }));
  try {
    await saveStudyAs(path);
    const r = await studyApi.merge(path, k);
    await studyApi.status(path, true, k); await followWholeTables(); await refreshLoop();
    notify(t("nrMerged", { back: r.back, sent: r.sent }) + keptSaid(t, r));
  } catch (e) { notifyError(e); }
}
