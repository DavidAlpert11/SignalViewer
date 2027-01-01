/* LEAP: a report opens as a report, not as its source. Whoever comes to read (an example's *Show the result*, a ready
   report, the run's next step, a session) sees it in the whole width; whoever was editing finds the editor as left -
   *Write* / *Both* are one press away. How this computer's screen is used, so not saved in the session. */
import { useApp } from "./store";
import { madeAs } from "./reportDoc";

export type ReportView = "write" | "both" | "show";
const KEY = "sv.rdEdit";
const OLD = "sv.rdView";          // 1.65.1's: it wrote "both" by itself, so only "write" says the person chose

/** The editing view the person chose here - null: never, or they read since. */
export function editingKept(): ReportView | null {
  try {
    const v = localStorage.getItem(KEY);
    return v === "write" || v === "both" ? v : localStorage.getItem(OLD) === "write" ? "write" : null;
  } catch { return null; }
}

/** What the Report screen shows when nothing was said: the editor as left; else a written report is read, and a
 *  report nobody wrote yet is there to be written. */
export const firstView = (kept: ReportView | null, written: boolean): ReportView => kept ?? (written ? "show" : "both");

function keep(v: ReportView | null) {
  try {
    localStorage.removeItem(OLD);
    if (v && v !== "show") localStorage.setItem(KEY, v); else localStorage.removeItem(KEY);
  } catch { /* per viewer only */ }
}
/** The person pressed a view, or typed. */
export function chooseView(v: ReportView): void { keep(v); useApp.setState({ reportView: v }); }
/** Somebody comes to read it - but whoever was editing a text of their own keeps the editor: Undo of the report that
 *  took its place brings the text back there. */
export function readReport(): void {
  const ws = useApp.getState().ws;
  if (editingKept() && ws.report?.doc?.text.trim() && !madeAs(ws)) return;
  chooseView("show");
}
/** The screen opens: a *Preview* left from reading means nothing on a report with nothing written (and none on the
 *  way) - it is there to be written. */
export function enterScreen(written: boolean, writing: boolean): void {
  if (!written && !writing && useApp.getState().reportView === "show") useApp.setState({ reportView: null });
}
/** Another work is on the screen (a session opened): nobody was editing its report. */
export function forgetEditing(): void { keep(null); useApp.setState({ reportView: null }); }
