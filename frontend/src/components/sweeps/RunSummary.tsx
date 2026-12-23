/* SM-E19 (owner, 2026-12-22: "that is what really runs"): Run settings closed - the real command of run 1, the folder it
   starts in and the folder the round writes to, as the server would use them. The loop's "Each run / Results read
   from" list was this, further down and with the placeholders left in. */
import { useT } from "../../i18n";
import { inFolder, useCommands } from "../../sweeps/commands";
import { defaultWorkers, joinCommand, resultsRead, resultsTold, runWhere } from "../../sweeps/setup";
import { useStudyPanel } from "../../sweeps/studyStore";

export function RunSummary({ k }: { k: number }) {
  const t = useT();
  const study = useStudyPanel((x) => x.study);
  const workers = useStudyPanel((x) => x.loopProgress?.launcher?.default_workers);
  const path = useStudyPanel((x) => x.path);
  const { p, hasCmd } = useCommands(true, k);
  if (!study) return null;
  const run = p?.runs[0], f = p?.folders;
  const where = runWhere(study);
  // not saved yet: the study's folder is not known - the folder as the study says it, no "starts in"
  const start = path ? run?.cwd ?? f?.start ?? "" : "";
  const out = path ? f?.results_dir ?? run?.results_dir ?? "" : resultsRead(study).replace(/[\\/][^\\/]*$/, "");
  const pattern = study.launcher?.results?.dir ? study.launcher.results.pattern || "*.csv" : "";
  // SM-E20: a folder under the study's own is shown from the study's folder on ("…/my_study/stat/round_1") - the whole
  // path in its tooltip; a temp or deep path filled six broken lines here. The command stays whole: it is what runs.
  const short = (x: string): string => {
    const nx = x.replace(/\\/g, "/"), up = (f?.study_dir ?? "").replace(/\\/g, "/").replace(/\/+$/, "").replace(/\/[^/]*$/, "");
    return up && nx.startsWith(`${up}/`) ? `…/${nx.slice(up.length + 1)}` : x;
  };
  return (
    <dl className="lp-what rs-sum">
      <dt>{t("rsRuns")}</dt>
      <dd>{hasCmd ? <><code dir="ltr"><bdi>{run?.command_text ?? joinCommand(study.launcher?.submit ?? [])}</bdi></code>
        <span className="hint">{where === "pc" ? t("lpLocal", { n: study.launcher?.local_workers || defaultWorkers(workers) }) : where === "wrapper" ? t("lpWrapper") : t("lpFarm")}</span></>
        : <span className="rs-none">{t("rsNoCommand")}</span>}</dd>
      {!!start && <><dt>{t("suCmdStart")}</dt><dd><code dir="ltr" title={start}><bdi>{short(start)}</bdi></code></dd></>}
      {!!out && <><dt>{t("rsWrites", { k: f?.round ?? k })}</dt><dd><code dir="ltr" title={inFolder(out, pattern)}><bdi>{short(inFolder(out, pattern))}</bdi></code>
        {hasCmd && !resultsTold(study) && <span className="rs-warn">{t("rsNotTold")}</span>}</dd></>}
    </dl>
  );
}
