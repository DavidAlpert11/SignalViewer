/* What the Run screen's Advanced holds that is not as usual, in a few words - on its button and its title. */
import { useT } from "../i18n";
import { defaultWorkers, runWhere } from "./setup";
import { useStudyPanel } from "./studyStore";

function useSaid(): string[] {
  const t = useT();
  const study = useStudyPanel((x) => x.study);
  const def = defaultWorkers(useStudyPanel((x) => x.loopProgress?.launcher?.default_workers));
  if (!study) return [];
  const l = study.launcher ?? {}, where = runWhere(study), pc = where === "pc", w = l.local_workers ?? def;
  return [where === "wrapper" ? t("suWrapper") : where === "farm" ? t("suFarm") : "",
    pc && l.local_workers ? (w > 1 ? t("suMoreParallel", { n: String(w) }) : t("suOneAtATime")) : "",
    pc && l.status?.run_timeout_s ? `${t("suTimeLimit")}: ${l.status.run_timeout_s}` : "",
    pc && l.on_fail?.retries ? `${t("suOnFail")}: ${l.on_fail.retries}` : "", pc && l.on_fail?.then === "stop" ? t("rnSaidStop") : "",
    pc && l.workdir?.per_run ? t("suWorkdir") : "", pc && l.windows === "shown" ? t("suWindowsShown") : "", pc && l.by_number ? t("suNum") : "", pc && l.results?.relative ? t("rnSaidRelative") : "",
    (l.merge?.by ?? "app") !== "app" ? `${t("suMerge")}: ${t(`suMerge_${l.merge!.by!}`)}` : "", !pc && l.status?.timeout_s ? `${t("suRoundLimit")}: ${l.status.timeout_s}` : ""].filter(Boolean);
}

/** What Advanced holds that is not the usual, said on its button; "": all as usual. */
export function useAdvancedChanged(): string {
  return useSaid().join(" · ");
}

/** The same, and when all is as usual what that is: its title. */
export function useAdvancedSaid(): string {
  const t = useT();
  const def = defaultWorkers(useStudyPanel((x) => x.loopProgress?.launcher?.default_workers));
  const changed = useAdvancedChanged();
  return changed || t("rnAdvUsual", { n: def });
}
