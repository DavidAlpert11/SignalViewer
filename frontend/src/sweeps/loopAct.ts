/* SM-E19: the loop's actions as Next runs' buttons start them (the main button, Run until, the stops, Start over), with
   what each asks first - and the stop rules said in a line. The screen: components/sweeps/LoopSection.tsx. */
import { joined, marked } from "../i18n/drawn";
import type { TFn } from "../i18n";
import { choose } from "../components/Overlays";
import { saveStudyDialog } from "../components/sweeps/StudyPanel";
import { askClean } from "./askClean";
import { notify, notifyError } from "./notify";
import { isUnsaved, loopAction, startOver, useStudyPanel } from "./studyStore";
import type { LoopMore, StartedOver, StopRules } from "./studyTypes";

/** Started over: where the rounds are now, and the result files when they were in a folder of their own. */
export function overSaid(t: TFn, r: StartedOver | undefined): string {
  const ltr = (x: string) => marked`\u2066${x}\u2069`;
  return (r?.moved_to ? t("lpStartedOverTo", { path: ltr(r.moved_to) }) : t("lpStartedOver"))
    + (r?.results?.length ? ` ${t("lpStartedOverFiles", { n: r.files ?? 0, path: joined(r.results.map(ltr), ", ") })}` : "");
}

type Act = "next" | "run" | "stop" | "stop_now" | "go_on" | "reset";

/** One of the loop's actions, with what it asks first: a place for the study, what Reset means, emptying the folder.
 *  shown (RN-2): the proposal the table shows - what is sent is that one, or nothing. manual: another round than the next (*Run the 4 again*). begin: later.
 *  false: nothing was started - a question was cancelled, or it was refused. */
export async function loopAct(t: TFn, a: Act, shown?: string, manual?: LoopMore["manual"], begin?: LoopMore["begin"]): Promise<boolean> {
  const { study, path } = useStudyPanel.getState();
  if ((a === "next" || a === "run") && (isUnsaved() || !path)) { if (!(await saveStudyDialog(t, "run"))) return false; }
  // the owner (2026-12-14): "to run anew I had to delete the whole folder" - Reset asks: round 1 again (the rounds'
  // folders moved aside, kept), or only the progress chart forgotten (the rounds stay; the next round goes on)
  if (a === "reset") {
    const sent = study?.history?.length ?? 0;
    const v = sent ? await choose(t("lpResetTitle"), t("lpResetText", { n: sent }),
      [{ value: "over", label: t("lpStartOver") }, { value: "progress", label: t("lpForgetProgress") }], "over") : "progress";
    if (v === null) return false;
    if (v === "over") {
      // the study is read again from its file after it: what was typed since is saved first (the columns were lost)
      if (isUnsaved() && !(await saveStudyDialog(t))) return false;
      try { notify(overSaid(t, await startOver())); return true; }
      catch (e) { notifyError(e); return false; }
    }
  }
  let clean: boolean | null | undefined;
  // SX2: a round by hand takes the envelope edited above (next.manual) - the server reads it from the saved study
  if (a === "next" || a === "run") {
    try { clean = await askClean(t, true); } catch (e) { notifyError(e); return false; }
    if (clean === null) return false;
  }
  try { return await loopAction(a, clean ?? undefined, (a === "next" && (shown || manual)) || begin ? { ...(a === "next" && shown ? { shown } : {}), ...(a === "next" && manual ? { manual } : {}), ...(begin ? { begin } : {}) } : undefined); } catch { return false; /* saved first above */ }
}

/** What the stop rules say, in a few words (the closed line of *Stop when*). */
export function stopSaid(t: TFn, stop: StopRules | null | undefined): string {
  const s = stop ?? {};
  const said = [s.max_rounds != null ? t("lpSaidRounds", { n: s.max_rounds }) : "", s.max_runs != null ? t("lpSaidRuns", { n: s.max_runs }) : "",
    s.converge_pct != null ? t("lpSaidPct", { p: s.converge_pct, n: s.converge_rounds ?? 2 }) : "", s.target != null ? t("lpSaidTarget", { v: s.target }) : "",
    s.hours != null ? t("lpSaidHours", { n: s.hours }) : ""].filter(Boolean);
  return said.length ? said.join(t("lpSaidOr")) : t("lpSaidDefault");
}
