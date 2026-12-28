/* A round that was written (*Only write the files*) and not sent: run from where it is said, with the study's command - once per
   session the exact command is shown first (W17). */
import { fmtInt, useT } from "../../i18n";
import { useApp } from "../../store";
import { askClean } from "../../sweeps/askClean";
import { notify, notifyError } from "../../sweeps/notify";
import { isUnsaved, launcherCommand, sendToLauncher, useStudyPanel } from "../../sweeps/studyStore";
import { confirmAsk } from "../Overlays";
import { saveStudyDialog } from "./StudyPanel";
import type { TableState } from "./RunTable";
import { isolated } from "../../sweeps/commandPresets";

let confirmedThisSession = false;                // W17: the launcher command is shown once per session

/** k: that round, by its number - never another (L1). main: there is nothing else to run. */
export default function RunWritten({ table, k, n, there, main }: { table: TableState; k: number; n: number; /** its results that are there: his own program ran them */ there: number; main: boolean }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const hasCmd = useStudyPanel((s) => !!s.study?.launcher?.submit?.length);
  const run = async () => {
    if (!useStudyPanel.getState().path || isUnsaved()) { if (!(await saveStudyDialog(t, "run"))) return; }
    try {
      const cmd = await launcherCommand(k);
      // all of them are there: they are read where they are, nothing is asked and nothing is sent
      if (cmd.there && !cmd.submitted) { await sendToLauncher(false, k); notify(t("rcReadThereDone", { k, n: fmtInt(cmd.there, lang) })); table.again(); return; }
      // A1: what the app noticed in the command (a column named like a built-in placeholder), above the command - asked
      // again whenever there is one
      const warn = cmd.warnings?.length ? t("cpSendWarnings", { list: cmd.warnings.join(" ") }) : undefined;
      if (!confirmedThisSession || warn) {
        if (!(await confirmAsk(t("cpSendTitle", { k }), t("cpSendText", { cwd: cmd.cwd, out: cmd.results_dir || cmd.cwd, n: cmd.submitted, cmd: isolated(cmd.command_text ?? cmd.command.join(" ")) }), t("cpSendOk"), false, warn))) return;
        confirmedThisSession = true;
      }
      const clean = cmd.there ? false : await askClean(t, false, k);                 // (what is there is his: it stays)
      if (clean === null) return;
      table.setView("sent");
      await sendToLauncher(clean, k);
      table.again();
    } catch (e) { notifyError(e); }
  };
  return <button className={`btn ${main && hasCmd ? "primary" : "outline"} sm rc-send`} disabled={!hasCmd && there < n} title={hasCmd || there >= n ? undefined : t("rsNoCommand")} onClick={() => { void run(); }}>{there >= n ? t("rcReadThere", { n: fmtInt(n, lang) }) : t("rcRunWritten", { k, n: fmtInt(n - there, lang) })}</button>;
}
