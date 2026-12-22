/* SM-E19 (owner, 2026-12-22: "that is what really runs"): Run settings closed - the real command of run 1, the folder it
   starts in and the folder the round writes to, as the server would use them. The loop's "Each run / Results read
   from" list was this, further down and with the placeholders left in. */
import { useT } from "../../i18n";
import { useCommands } from "../../sweeps/commands";
import { defaultWorkers, joinCommand, resultsRead, resultsTold, runWhere } from "../../sweeps/setup";
import { useStudyPanel } from "../../sweeps/studyStore";

/** A file pattern after its folder, with the folder's own separator. */
export const inFolder = (dir: string, name: string): string => (name ? `${dir.replace(/[\\/]+$/, "")}${dir.includes("\\") ? "\\" : "/"}${name}` : dir);

/** typed: there is a command; ok: nothing is missing for a run (the command, a word that tells the program where to
 *  write, no problem found by the server); problem: the server found one. */
export function useRunReady(k: number): { typed: boolean; told: boolean; problem: boolean; ok: boolean } {
  const study = useStudyPanel((x) => x.study);
  const { p, error, hasCmd } = useCommands(true, k);
  const told = !!study && resultsTold(study);
  const problem = hasCmd && (!!error || !!p?.problems.length);
  return { typed: hasCmd, told, problem, ok: hasCmd && told && !problem };
}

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
  return (
    <dl className="lp-what rs-sum">
      <dt>{t("rsRuns")}</dt>
      <dd>{hasCmd ? <><code dir="ltr"><bdi>{run?.command_text ?? joinCommand(study.launcher?.submit ?? [])}</bdi></code>
        <span className="hint">{where === "pc" ? t("lpLocal", { n: study.launcher?.local_workers || defaultWorkers(workers) }) : where === "wrapper" ? t("lpWrapper") : t("lpFarm")}</span></>
        : <span className="rs-none">{t("rsNoCommand")}</span>}</dd>
      {!!start && <><dt>{t("suCmdStart")}</dt><dd><code dir="ltr"><bdi>{start}</bdi></code></dd></>}
      {!!out && <><dt>{t("rsWrites", { k: f?.round ?? k })}</dt><dd><code dir="ltr"><bdi>{inFolder(out, pattern)}</bdi></code>
        {hasCmd && !resultsTold(study) && <span className="rs-warn">{t("rsNotTold")}</span>}</dd></>}
    </dl>
  );
}
