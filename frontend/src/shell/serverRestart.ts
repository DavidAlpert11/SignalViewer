/* RB-1: the page outlived its server. The local server was started again while the page stayed open: the new one has
   none of the page's files, so every plot was blank, for good, with no word. The server tells its start with every
   ping; when it is another one than the page first saw, one notice offers to read the open files again (the paths
   and the whole workspace are in the page: the same road as opening a session). */
import { translate } from "../i18n";
import { useApp } from "../store";

let first: string | null = null;       // the server this page's files were opened in

/** Has the server been started again since the page's files were opened? (the first answer only sets the mark) */
export function serverRestarted(start: string | undefined): boolean {
  if (!start) return false;
  if (first === null) { first = start; return false; }
  if (start === first) return false;
  first = start;                       // said once per restart
  return true;
}
export function forgetServer(): void { first = null; }

export function serverSeen(start: string | undefined): void {
  if (!serverRestarted(start)) return;
  const st = useApp.getState();
  if (!st.runs.length) return;         // nothing open: nothing was lost
  st.toast({ kind: "info", key: "server-restarted", ms: 600000, text: translate(st.lang, "serverRestarted"),
    action: { label: translate(st.lang, "serverRestartedReload"), run: () => { void reloadOpenFiles(); } } });
}

async function reloadOpenFiles(): Promise<void> {
  const { applyState, currentState } = await import("../files");
  await applyState(currentState(), { announce: false });
}
