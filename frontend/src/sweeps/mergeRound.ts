/* B2: the round's results read again - *Merge now* while it runs (a snapshot, in *More*), *Merge again* once it ended. */
import type { TFn } from "../i18n";
import { notify, notifyError } from "./notify";
import { studyApi } from "./studyApi";
import { useStudyPanel } from "./studyStore";

export async function mergeRound(t: TFn): Promise<void> {
  const { path } = useStudyPanel.getState();
  try {
    const r = await studyApi.merge(path);
    notify(t(r.partial ? "nrMergedNow" : "nrMerged", { back: r.back, sent: r.sent }));
    await studyApi.status(path, true);
  } catch (e) { notifyError(e); }
}
