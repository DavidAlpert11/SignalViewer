/* B2: the round's results read again - *Merge now* while it runs (a snapshot, in *More*), *Merge again* once it ended. */
import type { TFn } from "../i18n";
import { notify, notifyError } from "./notify";
import { studyApi } from "./studyApi";
import { useStudyPanel } from "./studyStore";
import type { RoundReport } from "./studyTypes";

/** ... of which some were read before and their files have moved aside since: where they are. */
export const keptSaid = (t: TFn, r: RoundReport): string => (!r.kept ? "" : ` ${r.kept.where ? t("tpDtKept", { n: r.kept.n, where: `\u2066${r.kept.where}\u2069` }) : t("tpDtKeptGone", { n: r.kept.n })}`);

export async function mergeRound(t: TFn): Promise<void> {
  const { path } = useStudyPanel.getState();
  try {
    const r = await studyApi.merge(path);
    notify(t(r.partial ? "nrMergedNow" : "nrMerged", { back: r.back, sent: r.sent }) + keptSaid(t, r));
    await studyApi.status(path, true);
  } catch (e) { notifyError(e); }
}
