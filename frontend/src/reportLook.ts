/* LEAP: a report opens as a report, not as its source. Whoever comes to read (an example's *Show the result*, a ready
   report, the run's next step, a session) sees it in the whole width; whoever was editing finds the editor as left -
   *Write* / *Both* are one press away. How this computer's screen is used, so not saved in the session. */
import { useApp } from "./store";

export type ReportView = "write" | "both" | "show";
const KEY = "sv.rdEdit";

/** The editing view the person chose here - null: never, or they read since. */
export function editingKept(): ReportView | null {
  try { const v = localStorage.getItem(KEY); return v === "write" || v === "both" ? v : null; } catch { return null; }
}

/** What the Report screen shows when nothing was said: the editor as left; else a written report is read, and a
 *  report nobody wrote yet is there to be written. */
export const firstView = (kept: ReportView | null, written: boolean): ReportView => kept ?? (written ? "show" : "both");

function keep(v: ReportView | null) {
  try { if (v && v !== "show") localStorage.setItem(KEY, v); else localStorage.removeItem(KEY); } catch { /* per viewer only */ }
}
/** The person pressed a view, or typed. */
export function chooseView(v: ReportView): void { keep(v); useApp.setState({ reportView: v }); }
/** Somebody comes to read it. */
export const readReport = (): void => chooseView("show");
/** Another work is on the screen (a session opened): nobody was editing its report. */
export function forgetEditing(): void { keep(null); useApp.setState({ reportView: null }); }
