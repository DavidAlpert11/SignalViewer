/* D4: the fix of one of the study's checks taken on the Run screen. */
import { translate } from "../i18n";
import { pickPath, useApp } from "../store";
import { forgetCommands } from "./commands";
import type { Check } from "./helpApi";
import { setRunOptions } from "./setup";
import { useSweeps } from "./state";
import { editStudy } from "./studyStore";
import { forgetChecks, takeFix } from "./useHelp";

/** A check's fix taken: an edit of the study, or - a folder - the choice of it. */
export async function fixCheck(c: Check, choice?: string): Promise<void> {
  if (await takeFix(c, choice)) return;
  if (c.fix?.code === "paste_command") useSweeps.setState({ pasteOpen: true });
  if (c.fix?.code !== "choose_folder") return;
  const folder = await pickPath({ mode: "folder", title: translate(useApp.getState().lang, "rxFolderPick"), ...(c.args?.program ? { lookFor: String(c.args.program).split(/[\\/]/).pop() } : {}) });
  if (folder) { forgetChecks(); forgetCommands(); editStudy((x) => setRunOptions(x, { folder })); }
}
