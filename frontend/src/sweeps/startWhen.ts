/* FIN-1 C2: when a press of Run begins - now, at a time, or when another study ends (RunBar's *Start*). */
import type { TKey } from "../i18n";
import type { LoopMore } from "./studyTypes";

export interface When { kind: "now" | "at" | "after"; /** "20:00" */ time: string; /** "2026-12-31"; "": the next such time */ date: string; /** a study's id on the Runs page */ after: string }
export const NOW: When = { kind: "now", time: "", date: "", after: "" };

/** What is sent, or why it cannot be; null: now. A time with no date is the next one: 08:00 typed at noon is tomorrow's. */
export function beginOf(w: When, running: string[], now = new Date()): { begin: NonNullable<LoopMore["begin"]> } | { why: TKey } | null {
  if (w.kind === "now") return null;
  if (w.kind === "after") return !w.after ? { why: "rnwPickStudy" } : running.includes(w.after) ? { begin: { after: w.after } } : { why: "rnwEndedMeanwhile" };
  const hm = /^(\d{1,2}):(\d{2})/.exec(w.time);
  if (!hm) return { why: "rnwPickTime" };
  const day = /^(\d{4})-(\d{2})-(\d{2})$/.exec(w.date);
  const at = day ? new Date(+day[1], +day[2] - 1, +day[3], +hm[1], +hm[2]) : new Date(now.getFullYear(), now.getMonth(), now.getDate(), +hm[1], +hm[2]);
  if (at <= now) {
    if (day) return { why: "rnwTimePassed" };
    at.setDate(at.getDate() + 1);                            // (by the calendar: a night the clock changes is no 24 hours)
  }
  return { begin: { at: at.getTime() / 1000 } };
}
