import type { TFn } from "../i18n";
import { choose, confirmAsk } from "../components/Overlays";
import { studyApi } from "./studyApi";
import { useStudyPanel } from "./studyStore";
import type { CleanWhen } from "./studyTypes";

/** EV3: before a round is sent - when the study says *ask* and its results folder holds files from before, the
 *  user says whether to empty it. next: the round the loop proposes (else the last round, sent as it is). undefined: nothing to ask (the study's own setting holds); null: cancelled. */
export async function askClean(t: TFn, next: boolean, round?: number): Promise<boolean | null | undefined> {
  const st = useStudyPanel.getState();
  const when: CleanWhen = st.study?.launcher?.results?.clean ?? "never";
  if (!st.path || !st.study?.launcher?.results?.dir || when !== "ask") return undefined;
  const pv = await studyApi.cleanPreview(st.path, next, round);
  if (!pv.files) return undefined;
  // never emptied by the app, and files there: the user's to decide - with them, or not now
  const bad = pv.dirs.find((d) => !d.allowed && d.files);
  if (bad) return (await confirmAsk(t("suCleanTitle", { k: pv.round }), bad.reason, t("suCleanKeepRun"))) ? false : null;
  const d = pv.dirs.find((x) => x.files) ?? pv.dirs[0];
  const v = await choose(t("suCleanTitle", { k: pv.round }), t("suCleanText", { path: d.path, n: pv.files, pattern: pv.pattern, k: pv.round }),
    [{ value: "empty", label: t("suCleanYes") }, { value: "keep", label: t("suCleanNo") }], "keep");      // E1: emptying is never chosen for the user
  return v === null ? null : v === "empty";
}
