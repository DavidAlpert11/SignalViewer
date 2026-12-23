/* RB-1: the work kept for the next start (the autosave) could fail in silence - a full disk, a folder that cannot be
   written - and the user learned it only after the crash it was for. One quiet notice per reason, not one per change
   of the workspace; said again only after it has worked in between. A stopped server has its own notice. */
import { translate } from "../i18n";
import { useApp } from "../store";

let said: string | null = null;        // the reason on screen (or dismissed): not said twice in a row

/** Should this failure be said? (the same reason as the last one: no) */
export function autosaveReasonIsNew(reason: string): boolean {
  if (reason === said) return false;
  said = reason;
  return true;
}
export function autosaveKept(): void { said = null; }

export function autosaveFailed(e: unknown): void {
  const st = useApp.getState();
  const reason = e instanceof Error ? e.message : String(e);
  if (reason === translate(st.lang, "serverGone")) return;
  if (!autosaveReasonIsNew(reason)) return;
  st.toast({ kind: "info", key: "autosave-failed", ms: 15000, text: translate(st.lang, "autosaveFailed", { reason }) });
}
